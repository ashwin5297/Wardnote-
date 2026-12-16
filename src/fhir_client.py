"""Read a single clinical resource from the hospital-configured FHIR R4 base."""
import http.client
import re
from urllib.parse import urlencode, urlsplit

from .hims import (CLINICAL_TYPES, MAX_BYTES, TYPES, UNUSABLE_STATUSES,
                   decoded, fhir_json, fhir_row, media, obj, objects, string)
from .scrubber import InputProblem

SEARCH_LIMIT = 20


def valid_id(value):
    return isinstance(value, str) and value not in {".", ".."} and re.fullmatch(r"[A-Za-z0-9.-]{1,64}", value)


class FhirClient:
    def __init__(self, base, token=None):
        try:
            endpoint = urlsplit(base)
            port = endpoint.port
        except ValueError:
            raise InputProblem("Invalid FHIR base URL.") from None
        if (not endpoint.hostname or endpoint.username is not None or endpoint.password is not None
                or endpoint.query or endpoint.fragment or any(c.isspace() for c in base)
                or not re.fullmatch(r"(?:/[A-Za-z0-9._~-]+)*/?", endpoint.path)
                or any(s in {".", ".."} for s in endpoint.path.split("/"))):
            raise InputProblem("Use the hospital FHIR base URL without credentials, query or fragment.")
        local = endpoint.hostname in {"127.0.0.1", "localhost", "::1"}
        if endpoint.scheme != "https" and not (endpoint.scheme == "http" and local and not token):
            raise InputProblem("Use HTTPS for hospital connections. Unauthenticated loopback HTTP is available for testing.")
        if token and (not token.isascii() or any(ord(c) <= 32 or ord(c) >= 127 for c in token)):
            raise InputProblem("The FHIR bearer token contains invalid characters.")
        self.endpoint = endpoint
        self.port = port
        self.prefix = endpoint.path.rstrip("/") + "/"
        self.base = endpoint.scheme + "://" + endpoint.netloc + self.prefix
        self.token = token

    def get(self, path, accept="application/fhir+json"):
        connector = http.client.HTTPSConnection if self.endpoint.scheme == "https" else http.client.HTTPConnection
        conn = connector(self.endpoint.hostname, self.port, timeout=15)
        headers = {"Accept": accept}
        if "?" in path:
            headers["Prefer"] = "handling=strict"
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        try:
            conn.request("GET", self.prefix + path, headers=headers)
            response = conn.getresponse()
            if response.status != 200:
                raise InputProblem(f"The hospital returned HTTP {response.status}. Check read access and resource availability.")
            if response.getheader("Content-Encoding", "identity").lower() != "identity":
                raise InputProblem("The hospital response requires an unsupported content encoding.")
            body = response.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise InputProblem("The hospital response exceeds 12 MiB.")
            return media(response.getheader("Content-Type", "")), body
        except (OSError, http.client.HTTPException, UnicodeError):
            raise InputProblem("Could not read the hospital endpoint. Check the URL, VPN and TLS configuration.") from None
        finally:
            conn.close()

    def capabilities(self):
        _, raw = self.get("metadata")
        doc = fhir_json(raw)
        if doc.get("resourceType") != "CapabilityStatement" or doc.get("fhirVersion") not in ("4.0.0", "4.0.1"):
            raise InputProblem("This connector requires a FHIR R4 (4.0.x) CapabilityStatement.")
        readable = set()
        searches = {}
        for rest in objects(doc.get("rest", [])):
            if rest.get("mode") != "server":
                continue
            for resource in objects(rest.get("resource", [])):
                kind = resource.get("type")
                if kind not in (*TYPES, "Binary"):
                    continue
                interactions = [i.get("code") for i in objects(resource.get("interaction", []))]
                if "read" not in interactions:
                    continue
                readable.add(kind)
                if kind in CLINICAL_TYPES and "search-type" in interactions:
                    params = [p.get("name") for p in objects(resource.get("searchParam", []))
                              if p.get("type") == "reference"]
                    for param in ("patient", "subject"):
                        if param in params:
                            searches[kind] = param
                            break
        return readable, searches

    def resources(self):
        return self.capabilities()[0]

    def verify_patient(self, resource, patient):
        reference = obj(resource.get("subject", {})).get("reference")
        expected = "Patient/" + patient
        if reference not in (expected, self.base + expected):
            raise InputProblem("Could not verify the patient on every result. No records imported.")

    def search(self, kind, patient):
        if kind not in CLINICAL_TYPES or not valid_id(patient):
            raise InputProblem("Enter one FHIR patient logical ID.")
        _, searches = self.capabilities()
        if kind not in searches:
            raise InputProblem("This hospital does not advertise patient search for this resource.")
        date_field = {"Observation": "effectiveDateTime", "DiagnosticReport": "issued",
                      "DocumentReference": "date"}[kind]
        query = urlencode({searches[kind]: "Patient/" + patient, "_count": SEARCH_LIMIT,
                           "_elements": "id,subject,status," + date_field})
        _, raw = self.get(kind + "?" + query)
        bundle = fhir_json(raw)
        if bundle.get("resourceType") != "Bundle" or bundle.get("type") != "searchset":
            raise InputProblem("The hospital did not return a FHIR search result.")
        entries = objects(bundle.get("entry", []))
        if len(entries) > SEARCH_LIMIT:
            raise InputProblem("The hospital exceeded the search limit. Use one resource ID.")
        results = []
        seen = set()
        for entry in entries:
            item = obj(entry.get("resource"))
            record_id = item.get("id")
            if (item.get("resourceType") != kind or not valid_id(record_id) or record_id in seen
                    or obj(entry.get("search", {})).get("mode", "match") != "match"):
                raise InputProblem("Unexpected result in the hospital search. Use one resource ID.")
            self.verify_patient(item, patient)
            seen.add(record_id)
            if item.get("status") in UNUSABLE_STATUSES:
                continue
            date = string(item.get(date_field, ""))[:10]
            results.append({"id": record_id, "date": date if re.fullmatch(r"\d{4}-\d\d-\d\d", date) else ""})
        more = any(link.get("relation") == "next" for link in objects(bundle.get("link", [])))
        return {"results": results, "more": more}

    def read(self, kind, record_id, *, patient=None):
        if kind not in TYPES or not valid_id(record_id):
            raise InputProblem("Choose a supported resource type and enter one FHIR logical ID.")
        if patient is not None and (kind not in CLINICAL_TYPES or not valid_id(patient)):
            raise InputProblem("Enter one FHIR patient logical ID.")
        supported = self.resources()
        if kind not in supported:
            raise InputProblem("The endpoint does not advertise read access for this resource.")
        _, raw = self.get(kind + "/" + record_id)
        resource = fhir_json(raw)
        if resource.get("resourceType") != kind or resource.get("id") != record_id:
            raise InputProblem("The returned resource does not match the requested type and ID.")
        if patient is not None:
            self.verify_patient(resource, patient)
        return fhir_row(resource, self.binary if "Binary" in supported else None)

    def binary(self, url, expected):
        # Accept exactly Binary/id relative to the configured base, or the same
        # absolute URL. Redirects, arbitrary attachment hosts and query URLs
        # never receive the site's credentials.
        path = url.removeprefix(self.base)
        parts = path.split("/")
        if len(parts) != 2 or parts[0] != "Binary" or not valid_id(parts[1]):
            raise InputProblem("Only a Binary resource at the configured hospital FHIR base can be retrieved.")
        kind, body = self.get(path, f"{expected}, application/fhir+json;q=0.9")
        if kind in {"application/fhir+json", "application/json"}:
            result = fhir_json(body)
            if (result.get("resourceType") != "Binary" or result.get("id") != parts[1]
                    or media(result.get("contentType", "")) != expected):
                raise InputProblem("The attachment does not match its Binary reference.")
            return decoded(result.get("data"))
        if kind != expected:
            raise InputProblem("The attachment media type differs from its clinical document.")
        return body
