# Wardnote · Desidentificação local de registros clínicos

[Wardnote](../../README.md) · [English](en.md) · [中文（简体）](zh.md) · [हिन्दी](hi.md) · [Español](es.md) · [العربية](ar.md) · [Français](fr.md) · [বাংলা](bn.md) · [Português](pt.md) · [Bahasa Indonesia](id.md) · [اردو](ur.md)

Uma profissão rara e o caminho até uma aldeia podem revelar a identidade de uma pessoa mesmo depois de ocultar o nome e o número do prontuário. Nesta nota fictícia, remova a referência à ponte e preserve a dose e o prazo de retorno.

![Comparação do registro original com o texto proposto, com a ponte da aldeia em destaque](../images/review-pt.png)

## Iniciar no modo hospitalar

[Baixe o ZIP](https://github.com/ashwin5297/Wardnote-/archive/refs/heads/main.zip) e extraia os arquivos. Instale o Python 3.10 ou mais recente. Abra o terminal na pasta que contém `app.py` e execute os comandos do seu sistema.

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

Abra [127.0.0.1:8765](http://127.0.0.1:8765). Em **Final review language**, escolha **Português**. Alguns menus continuam em inglês. O texto clínico não é traduzido. Para imagens, instale o pacote local `por` do Tesseract e confira o resultado com a imagem original.

## Testar com um prontuário fictício

Escolha **Import documents → Paste text**, cole o texto abaixo e clique em **Extract text**.

```text
Nome do paciente: Exemplo Fictício
Número do prontuário: EX-PT-91
Endereço: Rua Imaginária
Telefone: 0000000000
Data de nascimento: 04/07/1931
Idade: 94
Profissão: relojoeiro | Dose: metformina 500 mg
Trajeto: a ponte da aldeia
Plano: Sem vômitos. Retorno em 48 horas.
```

1. Confira a idade e a profissão separadamente. Para ocultar as duas, siga **Revisar alertas → Ocultar dado privado → Aplicar decisões**.
2. Clique em **Comparar e aprovar**. Selecione **a ponte da aldeia** no texto proposto e escolha **Ocultar → Aplicar alteração**. O trajeto será substituído por `<PRIVATE>`. O original permanece intacto.
3. Confira a metformina de 500 mg, a ausência de vômitos e o retorno em 48 horas. Compare novamente após cada alteração. Somente um revisor autorizado deve completar as quatro verificações e selecionar **Aprovar registro**. Em caso de dúvida, pule o registro.

Para pesquisa farmacêutica, exporte as citações revisadas em CSV ou JSON. Para treinar o MedGemma, revise a conversa inteira antes de usar o JSONL.

## Proteger os dados do paciente

O modo hospitalar desativa a IA externa e a cópia pelo aplicativo. Salve os arquivos em uma pasta criptografada sem sincronização na nuvem. Limpar a sessão não apaga os downloads. Teste os formulários do hospital com dados fictícios. Nunca publique dados de pacientes no GitHub.

[README](../../README.md) · [User guide (English)](../user-guide.md) · [JSONL](../../examples/synthetic-languages.jsonl)
