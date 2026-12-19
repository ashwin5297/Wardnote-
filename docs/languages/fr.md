# Wardnote · Retirer les identifiants des notes cliniques en local

[Wardnote](../../README.md) · [English](en.md) · [中文（简体）](zh.md) · [हिन्दी](hi.md) · [Español](es.md) · [العربية](ar.md) · [Français](fr.md) · [বাংলা](bn.md) · [Português](pt.md) · [Bahasa Indonesia](id.md) · [اردو](ur.md)

Une profession rare et un trajet précis peuvent révéler l’identité d’une personne même après le masquage du nom et du numéro de dossier. Dans cet exemple fictif, masquez le pont du hameau tout en conservant la dose et le délai de suivi.

![Comparaison de la note fictive et du texte proposé avec le pont du hameau en surbrillance](../images/review-fr.png)

## Démarrer en mode hôpital

[Téléchargez le ZIP](https://github.com/ashwin5297/Wardnote-/archive/refs/heads/main.zip) et décompressez-le. Installez Python 3.10 ou une version plus récente. Ouvrez un terminal dans le dossier contenant `app.py` et lancez les commandes adaptées à votre système.

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe check_offline.py
.\.venv\Scripts\python.exe app.py ui --hospital-mode
```

**macOS / Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python check_offline.py
.venv/bin/python app.py ui --hospital-mode
```

Ouvrez [127.0.0.1:8765](http://127.0.0.1:8765). Choisissez **Français** dans **Final review language**. Certains menus restent en anglais. Le texte clinique reste dans sa langue d’origine. Pour les images, installez le module local `fra` de Tesseract et comparez le résultat à l’image originale.

## Essayer avec un dossier fictif

Sélectionnez **Import documents → Paste text**, collez cette note et cliquez sur **Extract text**.

```text
Nom du patient: Exemple Fictif
Numéro de dossier: EX-FR-91
Adresse: Rue Imaginaire
Téléphone: 0000000000
Date de naissance: 04/07/1931
Âge: 94
Profession: horloger | Posologie: metformine 500 mg
Trajet: le pont du hameau
Suivi: Aucun vomissement. Contrôle dans 48 heures.
```

1. Examinez séparément l’âge et la profession. Masquez les deux en suivant **Vérifier les alertes → Masquer la donnée privée → Appliquer les choix**.
2. Cliquez sur **Comparer et approuver**. Sélectionnez **le pont du hameau** dans le texte proposé puis choisissez **Masquer → Appliquer**. Le trajet est remplacé par `<PRIVATE>`. L’original reste intact.
3. Vérifiez que le texte mentionne toujours la metformine à 500 mg, l’absence de vomissements et le contrôle dans 48 heures. Comparez à nouveau après chaque modification. Seule une personne habilitée peut effectuer les quatre vérifications puis choisir **Approuver le dossier**. En cas de doute, passez au dossier suivant.

Pour la recherche pharmaceutique, exportez les citations vérifiées en CSV ou JSON. Pour entraîner MedGemma, vérifiez toute la conversation avant d’utiliser le JSONL.

## Protéger les données des patients

Le mode hôpital désactive l’IA externe et la copie intégrée. Enregistrez les fichiers dans un dossier chiffré sans synchronisation dans le cloud. Effacer la session laisse les fichiers téléchargés sur l’appareil. Testez les formulaires de votre établissement avec des données fictives. Ne publiez jamais de données de patients sur GitHub.

[README](../../README.md) · [User guide (English)](../user-guide.md) · [JSONL](../../examples/synthetic-languages.jsonl)
