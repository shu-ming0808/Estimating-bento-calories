# A4 研究論文

`paper.tex` 與 `references.bib` 及本資料夾 `figures/` 為可編譯來源。使用 XeLaTeX → Biber → XeLaTeX → XeLaTeX。`kaiu.ttf` 是本機可選字型，不納入 Git；若沒有，依序使用 DFKai-SB 或 TeX Live 的 FandolKai-Regular。編譯產生的 `paper.pdf` 與暫存檔不作為來源版控。

結果章包含三條路徑起始／影像增強前版本的熱量 RMSE、食材比例鏈五外四內選參的 MAE/RMSE，以及旋轉／鏡射與三視角推論平均的四組對照。後者的官方 test 已在先前工作中被檢視，僅作探索性描述。調參與影像增強的程式和逐筆預測分別見 `scripts/run_ingredient_tuning.py`、`result/ingredient_tuning/`、`scripts/run_ingredient_augmentation.py` 與 `result/ingredient_augmentation/`。

另補入 PR #5 的熱量 RMSE 選參、逐輪細搜與折內熱量校準，分開報告未校準 $141.00$ 與校準後 $139.13$ kcal，並說明其與原四項營養 MAE 選參及影像增強的差別。來源為 `result/ingredient_chain_rmse_exploration/` 的探索紀錄；CSV 保留本機供分析，不納入 Git。編譯後的交付副本為 `output/pdf/meal_nutrition_paper.pdf`。

2026-12-13 依使用者要求，NN 旋轉／鏡射段落及後續結果統一為原始 N 張對增強 3N 張訓練影像，兩組均用相同設定訓練 100 epochs。正文只呈現資料擴充的改善率、四項 Holm 校正與配對差圖。直接／分解整體指標改善 2.05%／2.94%，校正 p=0.5147／0.1481，均未達顯著。來源為 `result/nn_augmentation/tripled_data_report.json`；舊分析與模型保留，本次未重訓。
