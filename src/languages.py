"""Offline wording for the final review. Clinical source text is never translated."""
CHECK_KEYS = ("age_dates", "places", "rare_details", "events")
REPLACEMENT_KEYS = ("area", "region", "facility", "adult", "older", "child", "date", "work", "condition", "event")


def language(name, ocr, title, checks, replacements, *, source, proposal, instructions, redact, generalize,
             apply, undo, approve, authorized, compared, hospital, download, rtl=False):
    return {
        "name": name, "ocr": ocr, "dir": "rtl" if rtl else "ltr", "title": title,
        "checks": dict(zip(CHECK_KEYS, checks, strict=True)),
        "replacements": {"redact": "<PRIVATE>", **dict(zip(REPLACEMENT_KEYS, replacements, strict=True))},
        "source": source, "proposal": proposal, "instructions": instructions, "redact": redact,
        "generalize": generalize, "apply": apply, "undo": undo, "approve": approve,
        "authorized": authorized, "compared": compared, "hospital": hospital, "download": download,
    }


LANGUAGES = {
    "en": language(
        "English", "eng", "Could this still identify someone?",
        ("Exact ages and calendar dates", "Small places, landmarks and travel routes",
         "Rare jobs, diagnoses and procedures", "Distinctive events and clues across sentences"),
        ("a local area", "the region", "a healthcare facility", "an adult", "an older adult", "a child",
         "a prior date", "an occupation", "a medical condition", "a past event"),
        source="Private source", proposal="Proposed output",
        instructions="Read across sentences. Several details together can point to one person. Check each group and remove unnecessary clues.",
        redact="Redact", generalize="Generalize", apply="Apply change", undo="Undo last change", approve="Approve record",
        authorized="I am authorized to review this record for the selected purpose.",
        compared="I compared this version with the source and checked names, contact details, doses, negations and timelines.",
        hospital="Hospital mode · External AI and copying are off.",
        download="I will save this file in approved encrypted storage outside cloud sync."),
    "zh": language(
        "中文（简体）", "chi_sim", "这些信息仍可能让人认出患者吗？",
        ("确切年龄和日期", "小地点、地标和出行路线", "罕见的职业、诊断和医疗操作", "特殊事件和分散在多句话中的线索"),
        ("当地某处", "该地区", "一家医疗机构", "一名成年人", "一名老年人", "一名儿童", "此前某日", "某种职业", "某种疾病", "过去的某件事"),
        source="保密原文", proposal="拟导出文本", instructions="请通读全文，考虑多条线索能否共同指向某个人。逐项检查并删除不必要的细节。",
        redact="遮盖", generalize="概括", apply="应用更改", undo="撤销上次更改", approve="批准此记录",
        authorized="我有权为所选用途审核此记录。", compared="我已将本版本与原文对照，并核查姓名、联系方式、剂量、否定表述和时间顺序。",
        hospital="医院模式 · 已禁用外部人工智能服务和复制功能。", download="我会将文件保存到获批且未开启云同步的加密存储位置。"),
    "hi": language(
        "हिन्दी", "hin", "क्या इन जानकारियों से अब भी किसी की पहचान हो सकती है?",
        ("सटीक उम्र और तारीखें", "छोटी बस्तियाँ, स्थानीय निशानियाँ और रास्ते", "दुर्लभ पेशे, निदान और चिकित्सीय प्रक्रियाएँ", "खास घटनाएँ और अलग-अलग वाक्यों में बिखरे संकेत"),
        ("एक स्थानीय क्षेत्र", "यह क्षेत्र", "एक स्वास्थ्य केंद्र", "एक वयस्क", "एक बुज़ुर्ग", "एक बच्चा", "पहले की कोई तारीख", "एक पेशा", "एक बीमारी", "एक पुरानी घटना"),
        source="गोपनीय मूल पाठ", proposal="प्रस्तावित पाठ", instructions="सभी वाक्य साथ पढ़ें। कई संकेत मिलकर पहचान बता सकते हैं। हर समूह जाँचें और गैरज़रूरी विवरण हटाएँ।",
        redact="छिपाएँ", generalize="सामान्य बनाएँ", apply="बदलाव लागू करें", undo="पिछला बदलाव हटाएँ", approve="रिकॉर्ड मंज़ूर करें",
        authorized="मुझे चुने गए उद्देश्य के लिए यह रिकॉर्ड जाँचने की अनुमति है।",
        compared="मैंने इस संस्करण का मूल से मिलान किया और नाम, संपर्क, खुराक, नकारात्मक कथन और समयक्रम जाँचे हैं।",
        hospital="अस्पताल मोड · बाहरी एआई और कॉपी करना बंद हैं।", download="मैं फ़ाइल को स्वीकृत, एन्क्रिप्टेड स्थान पर सहेजूँगा जहाँ क्लाउड सिंक बंद है।"),
    "es": language(
        "Español", "spa", "¿Estos datos aún podrían identificar a alguien?",
        ("Edades y fechas exactas", "Lugares pequeños, puntos de referencia y rutas", "Profesiones, diagnósticos y procedimientos poco frecuentes", "Sucesos singulares y pistas en distintas frases"),
        ("una zona local", "la región", "un centro sanitario", "una persona adulta", "una persona mayor", "un menor", "una fecha anterior", "una profesión", "una afección", "un suceso pasado"),
        source="Original confidencial", proposal="Texto propuesto", instructions="Lea las frases en conjunto. Varias pistas pueden identificar a una persona. Revise cada grupo y elimine los detalles innecesarios.",
        redact="Ocultar", generalize="Generalizar", apply="Aplicar cambio", undo="Deshacer el último cambio", approve="Aprobar registro",
        authorized="Tengo autorización para revisar este registro con el fin seleccionado.",
        compared="Comparé esta versión con el original y comprobé nombres, datos de contacto, dosis, negaciones y cronología.",
        hospital="Modo hospital · IA externa y copia desactivadas.", download="Guardaré el archivo en un espacio cifrado autorizado sin sincronización en la nube."),
    "ar": language(
        "العربية", "ara", "هل لا تزال هذه التفاصيل تكشف هوية شخص ما؟",
        ("الأعمار والتواريخ الدقيقة", "الأماكن الصغيرة والمعالم ومسارات التنقل", "المهن والتشخيصات والإجراءات النادرة", "الأحداث المميزة والقرائن الموزعة بين الجمل"),
        ("منطقة محلية", "المنطقة", "منشأة صحية", "شخص بالغ", "شخص مسن", "طفل", "تاريخ سابق", "مهنة ما", "حالة مرضية", "حدث سابق"),
        source="الأصل السري", proposal="النص المقترح", instructions="اقرأ الجمل معًا. قد تكشف القرائن مجتمعة هوية شخص. راجع كل فئة واحذف التفاصيل غير الضرورية.",
        redact="حجب", generalize="تعميم", apply="تطبيق التغيير", undo="التراجع عن آخر تغيير", approve="اعتماد السجل",
        authorized="لدي صلاحية مراجعة هذا السجل للغرض المحدد.",
        compared="قارنت هذه النسخة بالأصل وراجعت الأسماء وبيانات الاتصال والجرعات وعبارات النفي والتسلسل الزمني.",
        hospital="وضع المستشفى · تم تعطيل الذكاء الاصطناعي الخارجي والنسخ.", download="سأحفظ الملف في مساحة تخزين مشفرة ومعتمدة دون مزامنة سحابية.", rtl=True),
    "fr": language(
        "Français", "fra", "Ces détails permettent-ils encore d’identifier quelqu’un ?",
        ("Âges et dates exacts", "Petites localités, points de repère et trajets", "Professions, diagnostics et actes rares", "Événements singuliers et indices répartis entre plusieurs phrases"),
        ("une zone proche", "la région", "un établissement de santé", "une personne adulte", "une personne âgée", "un enfant", "une date antérieure", "une profession", "une affection", "un événement passé"),
        source="Original confidentiel", proposal="Texte proposé", instructions="Lisez les phrases ensemble. Plusieurs indices peuvent identifier une personne. Vérifiez chaque groupe et retirez les détails superflus.",
        redact="Masquer", generalize="Généraliser", apply="Appliquer", undo="Annuler la dernière modification", approve="Approuver le dossier",
        authorized="J’ai l’autorisation de vérifier ce dossier pour l’usage choisi.",
        compared="J’ai comparé cette version à l’original et vérifié les noms, les coordonnées, les doses, les négations et la chronologie.",
        hospital="Mode hôpital · IA externe et copie désactivées.", download="Je vais enregistrer le fichier dans un espace chiffré approuvé sans synchronisation dans le cloud."),
    "bn": language(
        "বাংলা", "ben", "এই তথ্য থেকে কি এখনও কাউকে শনাক্ত করা সম্ভব?",
        ("সঠিক বয়স ও তারিখ", "ছোট এলাকা, পরিচিত স্থান ও যাতায়াতের পথ", "বিরল পেশা, রোগনির্ণয় ও চিকিৎসা পদ্ধতি", "বিশেষ ঘটনা ও একাধিক বাক্যে ছড়ানো সূত্র"),
        ("স্থানীয় একটি এলাকা", "এই অঞ্চল", "একটি স্বাস্থ্যকেন্দ্র", "একজন প্রাপ্তবয়স্ক", "একজন বয়স্ক ব্যক্তি", "একটি শিশু", "আগের একটি তারিখ", "একটি পেশা", "একটি রোগ", "অতীতের একটি ঘটনা"),
        source="গোপনীয় মূল লেখা", proposal="প্রস্তাবিত লেখা", instructions="সব বাক্য একসঙ্গে পড়ুন। একাধিক সূত্র মিলিয়ে পরিচয় জানা যেতে পারে। প্রতিটি বিভাগ যাচাই করে অপ্রয়োজনীয় তথ্য সরান।",
        redact="আড়াল করুন", generalize="সাধারণীকরণ", apply="পরিবর্তন প্রয়োগ করুন", undo="শেষ পরিবর্তন বাতিল করুন", approve="নথি অনুমোদন করুন",
        authorized="নির্বাচিত উদ্দেশ্যে এই নথি যাচাই করার অনুমতি আমার আছে।",
        compared="মূল লেখার সঙ্গে মিলিয়ে নাম, যোগাযোগের তথ্য, ওষুধের মাত্রা, নেতিবাচক বক্তব্য ও সময়ক্রম যাচাই করেছি।",
        hospital="হাসপাতাল মোড · বাইরের এআই ও কপি বন্ধ আছে।", download="ফাইলটি অনুমোদিত এনক্রিপ্ট করা স্থানে রাখব যেখানে ক্লাউড সিঙ্ক বন্ধ আছে।"),
    "pt": language(
        "Português", "por", "Estes dados ainda podem identificar alguém?",
        ("Idades e datas exatas", "Pequenas localidades, pontos de referência e trajetos", "Profissões, diagnósticos e procedimentos raros", "Eventos marcantes e pistas em várias frases"),
        ("uma área próxima", "a região", "uma unidade de saúde", "uma pessoa adulta", "uma pessoa idosa", "uma criança", "uma data anterior", "uma profissão", "uma condição médica", "um evento passado"),
        source="Original confidencial", proposal="Texto proposto", instructions="Leia as frases em conjunto. Várias pistas podem identificar uma pessoa. Revise cada grupo e remova os detalhes desnecessários.",
        redact="Ocultar", generalize="Generalizar", apply="Aplicar alteração", undo="Desfazer última alteração", approve="Aprovar registro",
        authorized="Tenho autorização para revisar este registro para a finalidade selecionada.",
        compared="Comparei esta versão com o original e conferi nomes, contatos, doses, negações e cronologia.",
        hospital="Modo hospitalar · IA externa e cópia desativadas.", download="Salvarei o arquivo em armazenamento criptografado aprovado, sem sincronização em nuvem."),
    "id": language(
        "Bahasa Indonesia", "ind", "Apakah informasi ini masih bisa mengungkap identitas seseorang?",
        ("Usia dan tanggal yang tepat", "Lokasi kecil, penanda tempat dan rute perjalanan", "Pekerjaan, diagnosis dan tindakan yang langka", "Peristiwa khas dan petunjuk di beberapa kalimat"),
        ("suatu area setempat", "wilayah tersebut", "sebuah fasilitas kesehatan", "seorang dewasa", "seorang lansia", "seorang anak", "tanggal sebelumnya", "suatu pekerjaan", "suatu kondisi medis", "peristiwa terdahulu"),
        source="Sumber rahasia", proposal="Teks usulan", instructions="Baca semua kalimat bersama. Beberapa petunjuk dapat mengungkap identitas seseorang. Periksa setiap kelompok dan hapus rincian yang tidak perlu.",
        redact="Samarkan", generalize="Perumum", apply="Terapkan perubahan", undo="Batalkan perubahan terakhir", approve="Setujui catatan",
        authorized="Saya berwenang meninjau catatan ini untuk tujuan yang dipilih.",
        compared="Saya telah membandingkan versi ini dengan sumber serta memeriksa nama, kontak, dosis, pernyataan negatif dan urutan waktu.",
        hospital="Mode rumah sakit · AI eksternal dan penyalinan dinonaktifkan.", download="Saya akan menyimpan berkas di penyimpanan terenkripsi yang disetujui tanpa sinkronisasi awan."),
    "ur": language(
        "اردو", "urd", "کیا ان تفصیلات سے اب بھی کسی کی شناخت ہو سکتی ہے؟",
        ("درست عمریں اور تاریخیں", "چھوٹی بستیاں، مقامی نشانیاں اور سفر کے راستے", "نایاب پیشے، تشخیص اور طبی طریقۂ کار", "منفرد واقعات اور مختلف جملوں میں بکھرے اشارے"),
        ("ایک مقامی علاقہ", "یہ خطہ", "ایک مرکز صحت", "ایک بالغ شخص", "ایک بزرگ", "ایک بچہ", "ایک سابقہ تاریخ", "ایک پیشہ", "ایک طبی کیفیت", "ایک سابقہ واقعہ"),
        source="خفیہ اصل متن", proposal="مجوزہ متن", instructions="تمام جملے ایک ساتھ پڑھیں۔ کئی اشارے مل کر شناخت ظاہر کر سکتے ہیں۔ ہر زمرہ جانچیں اور غیر ضروری تفصیلات ہٹائیں۔",
        redact="چھپائیں", generalize="عمومی بنائیں", apply="تبدیلی لاگو کریں", undo="آخری تبدیلی واپس لیں", approve="ریکارڈ منظور کریں",
        authorized="مجھے منتخب مقصد کے لیے اس ریکارڈ کا جائزہ لینے کی اجازت ہے۔",
        compared="میں نے اس نسخے کا اصل سے موازنہ کر کے نام، رابطے، خوراک، نفی اور وقت کی ترتیب جانچ لی ہے۔",
        hospital="ہسپتال موڈ · بیرونی اے آئی اور نقل کرنا بند ہیں۔", download="میں فائل منظور شدہ انکرپٹڈ جگہ پر محفوظ کروں گا جہاں کلاؤڈ سنک بند ہے۔", rtl=True),
}


def controls(title, phrase, replace, next_match, clear, back, hint, recheck, storage):
    return dict(compare=title, phrase=phrase, replace=replace, next_match=next_match,
                clear=clear, back=back, hint=hint, recheck=recheck, storage=storage)


CONTROLS = {
    "en": controls("Compare before approval", "Phrase in proposed output", "Replace with", "Next match",
                   "Clear selection", "Go back", "Select text above or type a phrase",
                   "Check this version again for every task.",
                   "Exports and audit reports use your browser’s download location. Use a protected folder outside cloud sync. Clearing the session leaves saved files on your device."),
    "zh": controls("批准前对照检查", "拟导出文本中的短语", "替换为", "下一处", "清除选择", "返回", "选择上方文字或输入短语",
                   "请为每项用途重新检查此版本。", "导出文件和审核报告将保存到浏览器的下载位置。请使用不与云端同步的安全文件夹。清除会话后，已保存的文件仍会保留。"),
    "hi": controls("मंज़ूरी से पहले मिलान करें", "प्रस्तावित पाठ का अंश", "इससे बदलें", "अगला मिलान", "चयन हटाएँ", "वापस जाएँ", "ऊपर से पाठ चुनें या लिखें",
                   "हर उद्देश्य के लिए इस संस्करण को फिर जाँचें।", "फ़ाइलें और ऑडिट रिपोर्ट ब्राउज़र के डाउनलोड फ़ोल्डर में जाती हैं। क्लाउड सिंक से बाहर सुरक्षित फ़ोल्डर चुनें। सत्र साफ़ करने से सहेजी गई फ़ाइलें नहीं मिटतीं।"),
    "es": controls("Comparar antes de aprobar", "Frase del texto propuesto", "Reemplazar por", "Siguiente coincidencia", "Borrar selección", "Volver", "Seleccione texto o escriba una frase",
                   "Revise esta versión de nuevo para cada tarea.", "Los archivos y los informes se guardan en la ubicación de descargas del navegador. Elija una carpeta protegida sin sincronización en la nube. Al borrar la sesión se conservan los archivos guardados."),
    "ar": controls("المقارنة قبل الاعتماد", "عبارة في النص المقترح", "استبدال بعبارة", "التطابق التالي", "إلغاء التحديد", "رجوع", "حدّد نصًا أعلاه أو اكتب عبارة",
                   "راجع هذه النسخة مجددًا لكل مهمة.", "تُحفظ الصادرات وتقارير التدقيق في موقع تنزيلات المتصفح. اختر مجلدًا محميًا دون مزامنة سحابية. تبقى الملفات المحفوظة بعد مسح الجلسة."),
    "fr": controls("Comparer avant approbation", "Extrait du texte proposé", "Remplacer par", "Occurrence suivante", "Effacer la sélection", "Retour", "Sélectionnez ou saisissez le texte",
                   "Vérifiez à nouveau cette version pour chaque usage.", "Les fichiers et rapports sont enregistrés à l’emplacement de téléchargement du navigateur. Choisissez un dossier protégé sans synchronisation cloud. Effacer la session laisse les fichiers enregistrés sur l’appareil."),
    "bn": controls("অনুমোদনের আগে মিলিয়ে নিন", "প্রস্তাবিত লেখার অংশ", "এর পরিবর্তে", "পরবর্তী মিল", "নির্বাচন মুছুন", "ফিরে যান", "উপরে লেখা বাছুন বা টাইপ করুন",
                   "প্রতিটি কাজের জন্য এই সংস্করণটি আবার যাচাই করুন।", "ফাইল ও অডিট রিপোর্ট ব্রাউজারের ডাউনলোড স্থানে যায়। ক্লাউড সিঙ্ক ছাড়া সুরক্ষিত ফোল্ডার বাছুন। সেশন মুছলেও সংরক্ষিত ফাইল থেকে যায়।"),
    "pt": controls("Comparar antes de aprovar", "Trecho do texto proposto", "Substituir por", "Próxima ocorrência", "Limpar seleção", "Voltar", "Selecione ou digite o trecho",
                   "Confira esta versão novamente para cada tarefa.", "Arquivos e relatórios vão para o local de downloads do navegador. Escolha uma pasta protegida sem sincronização na nuvem. Os arquivos salvos permanecem após limpar a sessão."),
    "id": controls("Bandingkan sebelum menyetujui", "Frasa dalam teks usulan", "Ganti dengan", "Kecocokan berikutnya", "Hapus pilihan", "Kembali", "Pilih teks di atas atau ketik frasa",
                   "Periksa lagi versi ini untuk setiap tugas.", "Berkas dan laporan audit disimpan di lokasi unduhan peramban. Pilih folder terlindungi tanpa sinkronisasi awan. Berkas yang disimpan tetap ada setelah sesi dihapus."),
    "ur": controls("منظوری سے پہلے موازنہ کریں", "مجوزہ متن کا حصہ", "اس سے بدلیں", "اگلا نتیجہ", "انتخاب ختم کریں", "واپس جائیں", "اوپر سے متن منتخب کریں یا عبارت لکھیں",
                   "ہر کام کے لیے اس نسخے کو دوبارہ جانچیں۔", "فائلیں اور آڈٹ رپورٹیں براؤزر کے ڈاؤن لوڈ مقام پر محفوظ ہوتی ہیں۔ کلاؤڈ سنک کے بغیر محفوظ فولڈر منتخب کریں۔ سیشن صاف کرنے کے بعد بھی فائلیں محفوظ رہتی ہیں۔"),
}


def decisions(resolve, help_text, choose, mask, keep, apply, cancel, nearby, missing, single, multiple, compare, revoke):
    return dict(resolve=resolve, help=help_text, choose=choose, mask=mask, keep=keep, apply=apply, cancel=cancel,
                nearby=nearby, missing=missing, single=single, multiple=multiple, compare=compare, revoke=revoke)


DECISIONS = {
    "en": decisions(
        "Resolve findings", "This view contains private source text. Mask occupations. Keep a value only if you can confirm its clinical meaning. If uncertain, leave the record blocked.",
        "Choose a decision", "Mask as private", "Keep as a clinical value", "Apply decisions", "Cancel",
        "Check nearby details", "No exact match in this version.", "One match in the proposed output.",
        "Only this occurrence will change. Check every match.", "Compare & approve", "Undo approval"),
    "zh": decisions(
        "核查标记项", "此处显示保密原文。请遮盖职业。仅在确认临床含义后保留该值。如不确定，请保持记录锁定。",
        "请选择", "遮盖隐私信息", "保留为临床数据", "应用选择", "取消",
        "检查附近的细节", "未找到完全匹配项。", "拟导出文本中有一处匹配。", "仅更改这一处。请检查所有匹配项。", "对照并批准", "撤销批准"),
    "hi": decisions(
        "चिह्नित अंश जाँचें", "यहाँ गोपनीय मूल पाठ है। पेशा छिपाएँ। कोई मान तभी रखें जब उसका चिकित्सीय अर्थ पक्का हो। संदेह हो तो रिकॉर्ड रोके रखें।",
        "निर्णय चुनें", "निजी जानकारी छिपाएँ", "चिकित्सीय मान के तौर पर रखें", "निर्णय लागू करें", "रद्द करें",
        "आसपास के संकेत जाँचें", "इस संस्करण में सटीक मिलान नहीं मिला।", "प्रस्तावित पाठ में एक मिलान मिला।",
        "केवल यही अंश बदलेगा। हर मिलान जाँचें।", "मिलान और मंज़ूरी", "मंज़ूरी वापस लें"),
    "es": decisions(
        "Revisar hallazgos", "Esta vista muestra el original confidencial. Oculte las profesiones. Conserve un dato solo si confirma su significado clínico. Ante la duda, deje el registro bloqueado.",
        "Elija una opción", "Ocultar dato privado", "Conservar dato clínico", "Aplicar decisiones", "Cancelar",
        "Revise los detalles cercanos", "No hay coincidencias exactas.", "Una coincidencia en el texto propuesto.",
        "Solo cambiará esta aparición. Revise todas.", "Comparar y aprobar", "Revocar aprobación"),
    "ar": decisions(
        "مراجعة النتائج", "يعرض هذا القسم النص الأصلي السري. احجب المهن. احتفظ بالقيمة فقط عند التأكد من معناها الطبي. إذا شككت فاترك السجل محظورًا.",
        "اختر قرارًا", "حجب معلومة خاصة", "الاحتفاظ بقيمة طبية", "تطبيق القرارات", "إلغاء",
        "راجع التفاصيل القريبة", "لا يوجد تطابق تام.", "تطابق واحد في النص المقترح.",
        "سيتغير هذا الموضع فقط. راجع جميع التطابقات.", "المقارنة والاعتماد", "إلغاء الاعتماد"),
    "fr": decisions(
        "Vérifier les alertes", "Cette vue contient le texte original confidentiel. Masquez les professions. Ne gardez une valeur que si son sens clinique est confirmé. En cas de doute, laissez le dossier bloqué.",
        "Choisir une option", "Masquer la donnée privée", "Garder la valeur clinique", "Appliquer les choix", "Annuler",
        "Vérifier les détails proches", "Aucune correspondance exacte.", "Une occurrence dans le texte proposé.",
        "Seule cette occurrence changera. Vérifiez-les toutes.", "Comparer et approuver", "Retirer l’approbation"),
    "bn": decisions(
        "চিহ্নিত অংশ যাচাই করুন", "এখানে গোপনীয় মূল লেখা রয়েছে। পেশা আড়াল করুন। চিকিৎসাগত অর্থ নিশ্চিত হলেই তথ্য রাখুন। সন্দেহ থাকলে নথি আটকে রাখুন।",
        "সিদ্ধান্ত বাছুন", "ব্যক্তিগত তথ্য আড়াল করুন", "চিকিৎসার তথ্য হিসেবে রাখুন", "সিদ্ধান্ত প্রয়োগ করুন", "বাতিল",
        "কাছের তথ্য যাচাই করুন", "হুবহু মিল পাওয়া যায়নি।", "প্রস্তাবিত লেখায় একটি মিল পাওয়া গেছে।",
        "শুধু এই অংশ বদলাবে। প্রতিটি মিল যাচাই করুন।", "মিলিয়ে অনুমোদন করুন", "অনুমোদন বাতিল করুন"),
    "pt": decisions(
        "Revisar alertas", "Esta tela contém o original confidencial. Oculte profissões. Mantenha um valor apenas se confirmar seu significado clínico. Em caso de dúvida, deixe o registro bloqueado.",
        "Escolha uma opção", "Ocultar dado privado", "Manter valor clínico", "Aplicar decisões", "Cancelar",
        "Verifique os detalhes próximos", "Nenhuma correspondência exata.", "Uma ocorrência no texto proposto.",
        "Só esta ocorrência mudará. Verifique todas.", "Comparar e aprovar", "Revogar aprovação"),
    "id": decisions(
        "Tinjau temuan", "Tampilan ini memuat teks asli yang rahasia. Samarkan pekerjaan. Pertahankan nilai hanya jika makna klinisnya sudah dipastikan. Jika ragu, biarkan catatan diblokir.",
        "Pilih tindakan", "Samarkan data pribadi", "Pertahankan nilai klinis", "Terapkan keputusan", "Batal",
        "Periksa rincian di sekitar", "Tidak ada kecocokan persis.", "Satu kecocokan dalam teks usulan.",
        "Hanya bagian ini yang berubah. Periksa semua kecocokan.", "Bandingkan dan setujui", "Batalkan persetujuan"),
    "ur": decisions(
        "نشان زدہ حصے جانچیں", "یہاں خفیہ اصل متن دکھایا گیا ہے۔ پیشے چھپائیں۔ صرف وہ قدر رکھیں جس کا طبی مطلب واضح ہو۔ شک ہو تو ریکارڈ روکے رکھیں۔",
        "فیصلہ منتخب کریں", "نجی معلومات چھپائیں", "طبی قدر کے طور پر رکھیں", "فیصلے لاگو کریں", "منسوخ کریں",
        "آس پاس کی تفصیلات جانچیں", "ہوبہو مماثلت نہیں ملی۔", "مجوزہ متن میں ایک جگہ یہ عبارت ملی۔",
        "صرف یہ جگہ بدلے گی۔ ہر مماثلت جانچیں۔", "موازنہ اور منظوری", "منظوری واپس لیں"),
}

for code, pack in LANGUAGES.items():
    pack.update(CONTROLS[code])
    pack["decisions"] = DECISIONS[code]
