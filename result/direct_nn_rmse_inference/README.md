# Direct NN 與其餘五模型的 RMSE 配對檢定

此分析依使用者在檢視六模型表格後提出的要求進行；不預設 Direct NN 會顯著勝出。

## 方法與資料

使用既有固定設定六模型的原圖 OOF 預測，原 2,753 筆 train、原五個群組折、三種子。從預測重新計算並核對 90 筆折／模型／種子指標與 24 個表格 RMSE，未訓練模型或載入官方 test 特徵。
差值為 Direct NN 減比較模型的 RMSE；負值表示 Direct NN 誤差較低。每折先平均三種子，只保留五個配對差。用群組數比例修正的近似雙側 t 推論，自由度 4；四項營養×五模型共 20 項一起作 Holm 校正。需要平均差為負且校正 p<0.05，才支持該終點的 Direct NN RMSE 較低。並非看過方向後再挑單側檢定。
檢定量是五折等權平均的 RMSE 差；原表則先各種子串接全部 OOF 餐點算 RMSE，再平均三種子。兩者彙整方式不同，不能把折差區間直接當成表格 pooled RMSE 差的區間。

## 全部 20 項結果

| 終點 | 比較模型 | 平均折差 | 個別近似 95% 區間 | 未校正 p | Holm p（20 項） |
|---|---|---:|---|---:|---:|
| calories | Direct Ridge | -1.3236 | [-6.6431, 3.9958] | 0.5277 | 1.0000 |
| calories | Mass-density Ridge | -25.1780 | [-36.4327, -13.9234] | 0.0034 | 0.0684 |
| calories | Ridge ingredient chain | -9.0977 | [-18.5761, 0.3807] | 0.0561 | 0.9577 |
| calories | Mass-density NN | -1.8396 | [-8.7066, 5.0274] | 0.4983 | 1.0000 |
| calories | NN ingredient chain | -2.0622 | [-8.8465, 4.7221] | 0.4462 | 1.0000 |
| fat_g | Direct Ridge | -0.2895 | [-0.9745, 0.3955] | 0.3057 | 1.0000 |
| fat_g | Mass-density Ridge | -2.2099 | [-3.4963, -0.9235] | 0.0088 | 0.1680 |
| fat_g | Ridge ingredient chain | -0.6872 | [-1.5532, 0.1788] | 0.0923 | 1.0000 |
| fat_g | Mass-density NN | -0.1518 | [-0.3904, 0.0868] | 0.1520 | 1.0000 |
| fat_g | NN ingredient chain | -0.2535 | [-0.9002, 0.3932] | 0.3376 | 1.0000 |
| carb_g | Direct Ridge | -0.0942 | [-0.8488, 0.6603] | 0.7463 | 1.0000 |
| carb_g | Mass-density Ridge | -1.0102 | [-2.0430, 0.0225] | 0.0532 | 0.9577 |
| carb_g | Ridge ingredient chain | -1.1099 | [-2.6823, 0.4625] | 0.1216 | 1.0000 |
| carb_g | Mass-density NN | -0.0775 | [-0.3543, 0.1992] | 0.4801 | 1.0000 |
| carb_g | NN ingredient chain | -0.2921 | [-0.8135, 0.2293] | 0.1948 | 1.0000 |
| protein_g | Direct Ridge | 0.2873 | [-0.5070, 1.0816] | 0.3721 | 1.0000 |
| protein_g | Mass-density Ridge | -0.3048 | [-1.3338, 0.7242] | 0.4570 | 1.0000 |
| protein_g | Ridge ingredient chain | 0.0004 | [-1.5184, 1.5192] | 0.9994 | 1.0000 |
| protein_g | Mass-density NN | 0.0966 | [-0.3558, 0.5491] | 0.5851 | 1.0000 |
| protein_g | NN ingredient chain | 0.3759 | [-0.4318, 1.1837] | 0.2659 | 1.0000 |

20 項校正後，支持 Direct NN 較低的比較有 0 項，支持比較模型較低的有 0 項。所有未達門檻者均不能據此宣稱等效。

## 限制與重現

這是單次群組五折 RMSE 的近似修正分析，群組獨立性與名目檢定大小未獲保證。資料已反覆用於開發，不能視為新獨立測試，也不能以校正後不顯著推論模型沒有差異。餐點數比例敏感度見 summary.json；未依結果更換主要檢定或縮小多重比較家族。

方法參考：[Nadeau–Bengio (1999)](https://proceedings.neurips.cc/paper_files/paper/1999/hash/7d12b66d3df6af8d429c1a357d8b9e1a-Abstract.html)、[Bengio–Grandvalet (2004)](https://www.jmlr.org/papers/v5/grandvalet04a.html)。這裡採用的是專案的近似延伸，非宣稱原文已證明本設定有效。

```powershell
.venv/Scripts/python.exe -X utf8 scripts/analyze_direct_nn_rmse.py
```

plan.json 在計算這輪比較前記錄方向、家族與來源雜湊；因研究問題已在看過結果後形成，這不是事前登錄。CSV 留本機，Git 僅保留程式、計畫與 JSON／文字摘要。
