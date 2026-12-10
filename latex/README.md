# A4 研究論文

`paper.tex` 與 `references.bib` 及本資料夾 `figures/` 為可編譯來源。使用 XeLaTeX → Biber → XeLaTeX → XeLaTeX。`kaiu.ttf` 是本機可選字型，不納入 Git；若沒有，依序使用 DFKai-SB 或 TeX Live 的 FandolKai-Regular。編譯產生的 `paper.pdf` 與暫存檔不作為來源版控。

結果章包含三條路徑起始／影像增強前版本的熱量 RMSE、食材比例鏈五外四內選參的 MAE/RMSE，以及旋轉／鏡射與三視角推論平均的四組對照。後者的官方 test 已在先前工作中被檢視，僅作探索性描述。調參與影像增強的程式和逐筆預測分別見 `scripts/run_ingredient_tuning.py`、`result/ingredient_tuning/`、`scripts/run_ingredient_augmentation.py` 與 `result/ingredient_augmentation/`。
