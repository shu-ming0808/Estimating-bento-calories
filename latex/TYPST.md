# Typst 即時預覽版

`paper_typst.typ` 是從目前 A4 論文製作的 Typst 版本，與 `paper.tex` 共用 `figures/` 和 `references.bib`。兩份原始檔不會自動互相同步；之後修改論文內容時，需選定主要版本，並手動核對另一份。原有 XeLaTeX 排版仍可獨立編譯。

中文正文與標題使用標楷體（`DFKai-SB`，Windows 的 `kaiu.ttf`）；西文仍以襯線字型顯示。若在另一台電腦編譯，請先確認已安裝這套字型。

## VS Code 左右即時預覽

1. 安裝 **Tinymist Typst** 擴充套件（`myriad-dreamin.tinymist`）。
2. 開啟 `latex/paper_typst.typ`，按 `Ctrl+K` 再按 `V`；或 `Ctrl+Shift+P` 執行 **Typst Preview**。
3. 將預覽分頁拖到右側。打字會即時更新；移動原文游標會帶動預覽位置，點擊預覽也可跳回原文。
4. 要匯出 PDF 時，在命令面板搜尋 **Typst Export PDF**。匯出檔為 `paper_typst.pdf`，不會覆蓋 LaTeX 的 `paper.pdf`。平常編輯只需預覽，不必每次存檔後跑 XeLaTeX 與 Biber。

專案及 `latex/` 的 `.vscode/settings.json` 已設定預覽在打字時更新、原文游標移動時同步捲動。若舊 VS Code 視窗未載入新擴充套件，執行 **Developer: Reload Window**。

## 轉換範圍與核對

本版保留章節、圖、主要表格、公式與文獻，並已由 Tinymist 編譯成 A4 PDF。LaTeX 的 `tabularx` 等表格與交叉引用已手動修補。由於 LaTeX 與 Typst 的排版和數學語法不同，正式交稿前仍應以 `paper.tex` 逐項核對所有公式、表格、圖說與文獻；Typst 版目前供編輯體驗比較與後續遷移使用。
