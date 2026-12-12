# A4 研究論文

`paper.tex` 與 `references.bib` 及本資料夾 `figures/` 為可編譯來源。使用 XeLaTeX → Biber → XeLaTeX → XeLaTeX。`kaiu.ttf` 是本機可選字型，不納入 Git；若沒有，依序使用 DFKai-SB 或 TeX Live 的 FandolKai-Regular。編譯產生的 `paper.pdf` 與暫存檔不作為來源版控。

結果章包含三條路徑起始／影像增強前版本的熱量 RMSE、食材比例鏈五外四內選參的 MAE/RMSE，以及旋轉／鏡射與三視角推論平均的四組對照。後者的官方 test 已在先前工作中被檢視，僅作探索性描述。調參與影像增強的程式和逐筆預測分別見 `scripts/run_ingredient_tuning.py`、`result/ingredient_tuning/`、`scripts/run_ingredient_augmentation.py` 與 `result/ingredient_augmentation/`。

另補入 PR #5 的熱量 RMSE 選參、逐輪細搜與折內熱量校準，分開報告未校準 $141.00$ 與校準後 $139.13$ kcal，並說明其與原四項營養 MAE 選參及影像增強的差別。來源為 `result/ingredient_chain_rmse_exploration/` 的探索紀錄；CSV 保留本機供分析，不納入 Git。編譯後的交付副本為 `output/pdf/meal_nutrition_paper.pdf`。

2026-12-12 補入直接／分解 NN 旋轉鏡射的改善率、八項 Holm 校正與配對差圖。固定 100 epochs 的改善未通過校正；900 次更新的分解 NN 整體指標校正 p=0.0118，屬事後探索性近似推論。來源為 `result/nn_augmentation/inference.json`，不修改原先架構比較的結論。
