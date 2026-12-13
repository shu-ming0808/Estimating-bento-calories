# Beamer presentation

Upload `main.tex` and the entire `figures/` directory to Overleaf. Select **pdfLaTeX** as the compiler. The slides use the standard Madrid theme at Beamer's default 4:3 aspect ratio. The deck uses the existing figure names, plus `rmse_comparison.png` for the three-method bar chart.

The two handwritten note images were supplied by the authors. Their captions and surrounding explanation are in English, while the writing inside the original images is unchanged. The ResNet sketch illustrates the existing frozen backbone. The error hierarchy is a diagnostic concept, not a measurement of human error in this study.

The “Traditional Pipeline vs Direct NN” slide compares a multi-stage ingredient inference pipeline with direct nutrient prediction. “Direct” describes the prediction path; the ResNet-18 image backbone was frozen, so the complete image network was not trained end to end.

The three-method RMSE chart uses date-grouped five-fold out-of-fold predictions on the same training set. The ingredient-chain value is from its fixed-parameter chain. The later nested tuning did not show a clear gain and is reported separately. A subsequent rotation/reflection study reports a four-condition ablation and descriptive results on the previously viewed official test split; those test results are exploratory, not a new independent confirmation.

The original nested search selected four-nutrient standardized MAE. A separate follow-up slide reports PR #5's calorie-RMSE selection and fold-local calorie calibration: 141.00 kcal raw and 139.13 kcal calibrated OOF RMSE after sequential refinement. It separates calibration from parameter refinement and does not combine these results with image augmentation. Source records are in `result/ingredient_chain_rmse_exploration/`; prediction CSV files remain local and are excluded from Git. The compiled delivery copy is `output/pdf/meal_nutrition_beamer.pdf`.

The NN augmentation slides compare N original training images with 3N images formed by retaining every original and adding one rotation and one reflection. Both groups train for 100 epochs with the same settings and use the same original validation dishes. The four-comparison Holm-adjusted p values for the overall gains of 2.05% / 2.94% are 0.5147 / 0.1481. This report scope follows the user's clarification on 2026-12-13 and remains post-hoc and exploratory. The original models and broader analysis records remain unchanged. Current report data: `result/nn_augmentation/tripled_data_report.json`.
