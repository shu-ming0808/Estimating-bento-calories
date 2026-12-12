# CSV 留本機供分析與 Beamer 使用

依使用者要求，CSV 全部停止 Git 追蹤，GitHub 的目前主分支只保留程式、JSON 摘要、圖片與說明。CSV 在本機的原位置保留，程式的讀寫路徑維持原樣。這次沒有改寫或清除歷史提交。

PR #5 是食材比例鏈的後續探索，調整分類器 C、重量與比例 Ridge alpha、機率門控、top-k 及熱量線性校準；它與主要 NN 的四項營養標準化 MAE 調參分開。合併時保留主分支既有的旋轉／鏡射實驗紀錄，新增的 RMSE 探索另列於調參紀錄第11節。

## 本機檔案位置

| 用途 | 相對專案根目錄的位置 |
|---|---|
| PR #5 的全部 CSV | result/ingredient_chain_rmse_exploration/ 下各實驗子資料夾 |
| 最後一輪逐餐點預測 | result/ingredient_chain_rmse_exploration/share_alpha_refinement/validation_predictions.csv |
| 最後一輪校準前後比較 | result/ingredient_chain_rmse_exploration/share_alpha_refinement/calibrated_validation_predictions.csv |
| 各候選分數與選參 | 各子資料夾的 inner_search.csv、outer_choices.csv、calibration_choices.csv |
| 主要模型、NN 損失與其他舊結果 | 原有 result/ 子資料夾，路徑維持不變 |
| 固定切分與排除名單 | docs/provenance/week1/cohort.csv、exclusions.csv |
| 取消追蹤前的備份 | .local/csv_backups/pr5_20261212/files/，保留相同相對路徑 |
| 備份清單與 SHA256 | .local/csv_backups/pr5_20261212/manifest.json |

Beamer 後續分析直接讀取上述本機 CSV；圖與精簡表格可納入簡報，逐餐點 CSV 保持本機。最後一輪熱量 RMSE 約141.00 kcal，校準後139.13 kcal；屬同一訓練資料上的多輪探索，不能當作新獨立測試或與主要 MAE 選參等同。

## 防止再次上傳

- .gitignore 忽略所有大小寫副檔名的 CSV。
- 本機提交前執行 scripts/check_no_csv.py，檢查 Git 索引，包含以 git add -f 強制加入的 CSV。
- GitHub 的 Keep CSV files local 工作流程對 push 及 PR 再檢查一次。新 PR 若重新加入 CSV，檢查會失敗。

新 checkout 啟用本機提交檢查：

~~~powershell
git config --local core.hooksPath .githooks
python scripts/check_no_csv.py
~~~

Git 忽略規則與工作流程不會從其他人的電腦取得這些本機檔案。新 clone 需要另外從本機備份複製 CSV，或按資料流程重建；固定 cohort 是重現既有切分的必要檔案，請一起保留。其他已存在的 checkout 更新到此版本時，Git 可能移除先前被追蹤的 CSV，應先自行備份再同步。本次主要工作資料夾已完成備份及內容核對。
