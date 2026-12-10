# Beamer presentation

Upload `main.tex` and the entire `figures/` directory to Overleaf. Select **pdfLaTeX** as the compiler. The slides use the standard Madrid theme at Beamer's default 4:3 aspect ratio. The deck uses the existing figure names, plus `rmse_comparison.png` for the three-method bar chart.

The two handwritten note images were supplied by the authors. Their captions and surrounding explanation are in English, while the writing inside the original images is unchanged. The ResNet sketch illustrates the existing frozen backbone. The error hierarchy is a diagnostic concept, not a measurement of human error in this study.

The “Traditional Pipeline vs Direct NN” slide compares a multi-stage ingredient inference pipeline with direct nutrient prediction. “Direct” describes the prediction path; the ResNet-18 image backbone was frozen, so the complete image network was not trained end to end.

The three-method RMSE chart uses date-grouped five-fold out-of-fold predictions on the same training set. The ingredient-chain value is from its fixed-parameter chain. The later nested tuning did not show a clear gain and is reported separately. A subsequent rotation/reflection study reports a four-condition ablation and descriptive results on the previously viewed official test split; those test results are exploratory, not a new independent confirmation.
