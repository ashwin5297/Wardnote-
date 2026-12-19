# Wardnote · 在本地审核临床记录并去除身份信息

[Wardnote](../../README.md) · [English](en.md) · [中文（简体）](zh.md) · [हिन्दी](hi.md) · [Español](es.md) · [العربية](ar.md) · [Français](fr.md) · [বাংলা](bn.md) · [Português](pt.md) · [Bahasa Indonesia](id.md) · [اردو](ur.md)

删去姓名和病历号后，职业和出行路线仍可能暴露患者身份。在这份虚构病历中，小岛上的渡口就是一条线索。使用 Wardnote 可以遮盖这些细节，同时保留药物剂量和复诊时间。

![对照虚构病历原文和拟导出文本，突出显示需要处理的渡口信息](../images/review-zh.png)

## 启动医院模式

[下载 ZIP 文件](https://github.com/ashwin5297/Wardnote-/archive/refs/heads/main.zip)并解压。安装 Python 3.10 或更高版本，在包含 `app.py` 的目录中打开终端，运行适合本机的命令。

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

打开 [127.0.0.1:8765](http://127.0.0.1:8765)，在 **Final review language** 中选择 **中文（简体）**。部分菜单仍为英文，病历原文不会自动翻译。扫描件需要本地 Tesseract `chi_sim` 语言包。请对照原图核实识别结果。

## 用虚构病历练习

选择 **Import documents → Paste text**，粘贴下面的记录，再点击 **Extract text**。

```text
患者姓名：虚构甲乙
病历号：EX-ZH-91
地址：示例街甲号
电话：0000000000
出生日期：04/07/1931
年龄：94
职业：钟表匠 | 剂量：二甲双胍 500 mg
路线：小岛东侧的渡口
医嘱：无呕吐。48 小时后复诊。
```

1. 分别核查年龄和职业。两项均选择遮盖，再应用选择。操作顺序为 **核查标记项 → 遮盖隐私信息 → 应用选择**。
2. 点击 **对照并批准**，在拟导出文本中选中 **小岛东侧的渡口**，然后选择 **遮盖 → 应用更改**。路线变为 `<PRIVATE>`，原文保持不变。
3. 确认二甲双胍 500 mg、无呕吐和 48 小时后复诊都已保留。修改后请重新对照全文。只有获授权的审核人员完成四项检查后才能点击 **批准此记录**。如有疑问，请跳过该记录。

药物研究可将审核过的原文摘录导出为 CSV 或 JSON。使用 JSONL 训练 MedGemma 前，请核对完整对话。

## 保护患者信息

医院模式禁用外部人工智能和内置复制功能。请把下载文件保存到不与云端同步的加密目录。清除会话不会删除已保存的文件。使用前请用虚构数据验证本院表格。切勿将患者信息上传到 GitHub。

[README](../../README.md) · [User guide (English)](../user-guide.md) · [JSONL](../../examples/synthetic-languages.jsonl)
