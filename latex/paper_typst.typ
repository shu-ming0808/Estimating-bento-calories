// Typst preview edition of paper.tex. The two source files are maintained separately.
// Shared assets: figures/ and references.bib.
#set terms(hanging-indent: 1.5em)

#set table(
  inset: 6pt,
  stroke: none
)

#let horizontalrule = line(start: (25%,0%), end: (75%,0%))
// Polyfill divider to allow compiling with typst < 0.15:
#let divider = if "divider" in std { divider } else { horizontalRule }

#show figure.where(
  kind: table
): set figure.caption(position: top)

#show figure.where(
  kind: image
): set figure.caption(position: bottom)

#let content-to-string(content) = {
  if content.has("text") {
    content.text
  } else if content.has("children") {
    content.children.map(content-to-string).join("")
  } else if content.has("body") {
    content-to-string(content.body)
  } else if content == [ ] {
    " "
  }
}
#let conf(
  title: none,
  subtitle: none,
  authors: (),
  keywords: (),
  date: none,
  abstract-title: none,
  abstract: none,
  thanks: none,
  cols: 1,
  margin: (x: 1.25in, y: 1.25in),
  paper: "us-letter",
  lang: "en",
  region: "US",
  font: none,
  fontsize: 11pt,
  mathfont: none,
  codefont: none,
  linestretch: 1,
  sectionnumbering: none,
  linkcolor: none,
  citecolor: none,
  filecolor: none,
  pagenumbering: "1",
  doc,
) = {
  set document(
    title: title,
    keywords: keywords,
  )
  set document(
      author: authors.map(author => content-to-string(author.name)).join(", ", last: " & "),
  ) if authors != none and authors != ()
  set page(
    paper: paper,
    margin: margin,
    numbering: pagenumbering,
    columns: cols
  )

  set par(
    justify: true,
    leading: linestretch * 0.65em,
    spacing: 0.55em,
    first-line-indent: (amount: 2em, all: false),
  )
  set text(lang: lang,
           region: region,
           size: fontsize)

  set text(font: font) if font != none
  show math.equation: set text(font: mathfont) if mathfont != none
  show raw: set text(font: codefont) if codefont != none

  set heading(numbering: sectionnumbering)
  set math.equation(numbering: "(1)")
  show heading: set text(font: "Microsoft JhengHei UI", weight: "bold")

  show link: set text(fill: rgb(content-to-string(linkcolor))) if linkcolor != none
  show ref: set text(fill: rgb(content-to-string(citecolor))) if citecolor != none
  show link: this => {
    if filecolor != none and type(this.dest) == label {
      text(this, fill: rgb(content-to-string(filecolor)))
    } else {
      text(this)
    }
  }

  if title != none {
    place(top, float: true, scope: "parent", clearance: 4mm, block(below: 1em, width: 100%)[
      #if title != none {
        align(center, block[
            #text(weight: "bold", size: 1.5em, hyphenate: false)[#title #if thanks != none {
                footnote(thanks, numbering: "*")
                counter(footnote).update(n => n - 1)
              }]
            #(
              if subtitle != none {
                parbreak()
                text(weight: "bold", size: 1.25em, hyphenate: false)[#subtitle]
              }
             )])
      }

      #if authors != none and authors != [] {
        let count = authors.len()
        let ncols = calc.min(count, 3)
        grid(
          columns: (1fr,) * ncols,
          row-gutter: 1.5em,
          ..authors.map(author => align(center)[
            #author.name \
            #author.affiliation \
            #author.email
          ])
        )
      }

      #if date != none {
        align(center)[#block(inset: 1em)[
            #date
          ]]
      }

      #if abstract != none {
        block(inset: 2em)[
          #text(weight: "semibold")[#abstract-title] #h(1em) #abstract
        ]
      }
    ])
  }
  doc
}
#show: doc => conf(
  paper: "a4",
  margin: (x: 22mm, y: 22mm),
  lang: "zh",
  region: "TW",
  font: ("PMingLiU", "Times New Roman"),
  sectionnumbering: "1.",
  linestretch: 1.22,
  title: [#strong[基於餐點影像的營養含量估計與誤差分析 \
直接預測、重量與營養密度分解及食材推論鏈的比較]],
  authors: (
    ( name: [張書鳴],
      affiliation: "",
      email: "" ),
    ( name: [梁祐誠],
      affiliation: "",
      email: "" ),
    ),
  date: [2026 December 21],
  abstract-title: [Abstract],
  abstract: [本研究以 Nutrition5k 的俯視 RGB 餐點影像與固定 ResNet-18
特徵， 比較直接預測及「整餐重量乘每克營養」兩種方法，
並以食材重量推論鏈檢查分階段預測的誤差。 先以 $2\,753$ 筆訓練資料選模，
再對事前保留的 $506$ 筆測試資料評估四個主要模型。
分解神經網路在該次測試的熱量平均絕對誤差為 $81.18$ kcal， 直接神經網路為
$84.13$ kcal； 但訓練資料的重複分組驗證未提供分解方法
優於直接方法的足夠證據。 後續補齊三條路徑的 Ridge／NN 固定設定對照， NN
食材鏈的四項營養標準化 MAE 較 Ridge 食材鏈低約 $14.58 %$，
但未提供其優於直接 NN 的足夠證據。
分解模型的重量與密度預測可用於誤差診斷， 測試中高熱量餐則有低估傾向。
後續損失與架構對照均在已檢視測試結果後使用訓練資料完成，
屬探索性分析。本研究結果限於固定特徵與資料集拍攝條件。

],
  pagenumbering: "1",
  cols: 1,
  doc,
)


= 緒論
<sec:introduction>
== 研究背景與動機
<研究背景與動機>
本研究的動機源於團隊成員的健身經驗， 以及對餐點熱量與蛋白質資訊的需求。
近年健身與體態管理受到重視， 運動署新聞稿引述 114 年運動現況調查指出，
國內規律運動人口比例達 35.6% @sports_survey_114，
使便利的飲食記錄工具具有生活應用價值。

日常飲食記錄通常需要手動查詢食材與估計份量，
對包含多種食材的餐點尤其費時。 利用照片輔助估計營養資訊，
有機會降低記錄負擔， 但仍須處理食材辨識、份量估計及遮蔽等問題。

本研究將採用具有食材、重量與營養標註的 Nutrition5k 資料集
@thames2021nutrition5k， 結合遷移學習與統計模型，
在共同影像特徵下比較直接預測、 營養密度與重量分解，以及食材推論鏈，
並分析各步驟誤差對最終營養預測的影響。

== 研究問題與目的
<研究問題與目的>
本研究以餐點 RGB 影像為輸入，
最終目標為整餐熱量、脂肪、碳水化合物與蛋白質。
在相同固定影像特徵下，研究問題依實際完成的 評估程序分為三項：

+ 四個預先指定的直接與整餐分解模型， 在首次保留測試上的營養誤差如何？
  在訓練資料內的公平 NN 對照中， 分解方法是否有優於直接方法的證據？

+ 在共同的訓練資料折外驗證中，
  初步食材推論鏈與直接、整餐分解方法表現有何差異？
  食材重量、整餐重量與營養密度的中間結果 能否協助定位最終營養誤差？

+ 調整最終營養損失與局部正則化設定後， 訓練資料折外誤差如何改變？
  各對照的資料範圍及選參程序是否足以支持其判讀？

四個主要模型使用相同測試資料；
食材鏈的早期與選參對照使用訓練資料折外驗證，
後續影像增強另列已檢視測試資料的探索性成績。 三種證據分開報告。

== 研究貢獻
<研究貢獻>
本研究以預測架構比較與誤差分析為主要定位， 主要工作如下：

+ #strong[建立具有共同比較條件的營養預測實驗。]
  在相同影像資料、資料切分與特徵擷取方式下，
  比較直接預測、整餐分解與食材推論鏈，
  降低不同輸入條件對比較結果的干擾。 同時明確記錄各方法使用的訓練標註，
  以呈現監督資訊的差異。

+ #strong[建構具有明確中間結果的食材推論鏈。]
  依序預測食材存在機率與各食材重量，
  再利用固定的食材營養表計算整餐營養，
  使最終預測能夠對應至可檢查的食材與份量估計。

+ #strong[分析模型選擇與中間誤差的影響。]
  結合課堂中的分類、迴歸與模型評估方法， 比較不同統計模型的表現，
  並透過消融實驗與誤差分析， 釐清食材辨識、重量估計及營養加總
  對整體預測結果的影響。

上述比較以最終營養誤差為共同終點， 並以中間量分析預測失準的可能來源；
各方法使用的額外訓練標註及評估資料另行交代。

= 資料與前處理
<sec:data>
== 資料來源
<資料來源>
本研究使用 Nutrition5k 資料集的俯視 RGB 影像、 食材重量及營養標註
@thames2021nutrition5k@nutrition5k_repo。 圖~@fig:data-examples
呈現單一主體、多食材餐點， 以及疑似標籤異常的樣本。

#figure(
  grid(
    columns: (1fr, 1fr), gutter: 9pt,
    align(center)[#image("figures/data_olives.png", width: 80%) \\ (a) 橄欖],
    align(center)[#image("figures/data_eggs.png", width: 80%) \\ (b) 炒蛋],
    align(center)[#image("figures/data_mixed.png", width: 80%) \\ (c) 多食材餐點],
    align(center)[#image("figures/data_label_anomaly.png", width: 80%) \\ (d) 疑似標籤異常],
  ),
  caption: [Nutrition5k 訓練影像示例。(d) 的白飯重量標註為 2,991 g，與影像所見份量明顯不相稱。],
)
<fig:data-examples>

== 資料格式與標註內容
<資料格式與標註內容>
影像與 CSV 以 `dish_id` 對應。 餐點 CSV 無表頭，前六欄為餐點編號、
整餐熱量、重量、脂肪、碳水化合物與蛋白質；
後續每七欄記錄一種食材的編號、名稱、克數及四項營養。
另有食材字典提供每克營養值。 熱量單位為 kcal，其餘數值單位為 g；
標註未提供逐食材框選或分割範圍。

== 影像前處理
<影像前處理>
本研究沿用已縮放並補邊至 $224 times 224$ 的影像。 載入時轉為
$3 times 224 times 224$ 的 RGB 浮點數張量， 將像素除以 255，再以
ImageNet 固定均值與標準差正規化。 接著由固定參數的 ResNet-18 擷取 512
維共同特徵， 供各比較方法使用。

== 資料切分與品質檢查
<資料切分與品質檢查>
本研究保留官方訓練與測試歸屬。 其中訓練樣本 `dish_1560974769` 的 CSV
標示白飯 2,991 g、整餐 3,051 g、 熱量約 3,943
kcal；影像所見份量與此重量明顯不相稱，
因此列為疑似標籤異常，於建模前排除， 並保留原始檔與排除紀錄。

排除後共 3,259 張，包含訓練集 2,753 張、 測試集 506
張；影像皆可解碼並對應標註， 兩集合無相同編號或完全相同影像。
後續驗證切分將考量同餐盤逐次加菜的群組關係。

== 資料探索與描述統計
<資料探索與描述統計>
表~@tab:data-description 為排除異常樣本後，
訓練集各目標的平均值、樣本標準差與四分位數。
後續資料驅動的前處理與選參僅使用訓練資料。

#figure(
  align(center)[#table(
    columns: 6,
    align: (left,right,right,right,right,right,),
    table.header([變數（單位）], [平均], [標準差], [Q1], [中位數], [Q3],),
    table.hline(),
    [熱量（kcal）], [253.68], [209.55], [81.95], [208.12], [376.53],
    [重量（g）], [217.03], [153.93], [94.00], [179.00], [308.00],
    [脂肪（g）], [12.71], [13.41], [1.89], [8.95], [18.81],
    [碳水化合物（g）], [19.04], [15.80], [6.34], [15.36], [27.51],
    [蛋白質（g）], [18.08], [20.19], [2.17], [11.51], [28.27],
  )]
  , caption: [訓練集目標的描述統計（$n = 2\,753$；四分位數依訓練資料計算）。]
  , kind: table
  )
<tab:data-description>

#figure(image("figures/data_eda.png", width: 96.0%),
  caption: [
    訓練集熱量分布及重量與熱量的關係； 只使用排除異常後的 $2\,753$
    筆訓練餐點。 虛線為熱量中位數。
  ]
)
<fig:data-eda>

圖~@fig:data-eda 顯示熱量分布向高值延伸；
不同餐點即使重量相近，熱量仍有差異。 表~@tab:data-description 的熱量 Q3
為 $376.53$ kcal， 後文高熱量組的門檻由此訓練側數值事前固定。
這些描述統計不代表模型已能從照片辨認油脂或實際份量。

= 理論基礎與研究方法
<sec:methods>
== 問題設定與符號定義
<問題設定與符號定義>
設第 $i$ 筆餐點的俯視 RGB 影像為 $I_i$， 固定影像編碼器產生的特徵為
$bold(x)_i = phi(I_i) in RR^512$。
預測目標依序為整餐熱量、脂肪、碳水化合物與蛋白質， 記為
$bold(y)_i = (y_(i 1), dots.h, y_(i 4))$； 第一項以 kcal
計，其餘三項以 g 計。 整餐重量記為 $m_i > 0$（g）， 每克營養密度為
$bold(q)_i = bold(y)_i\/m_i$。
資料章（第~@sec:data~節）說明影像、標註與切分。

對食材推論鏈，令 $j = 1, dots.h, J$ 為食材字典索引， 本資料的
$J = 555$。 $a_(i j) in {0, 1}$ 表示餐點 $i$ 是否含食材 $j$，
$w_(i j) gt.eq 0$ 為該食材重量（g）， $c_(j k)$ 為食材 $j$ 的第 $k$
項每克營養值。 字典中的 $c_(j k)$ 是固定換算係數，不由影像模型學習。
三條路徑都輸出四維整餐預測 $hat(bold(y))_i$，
但各路徑需要的中間訓練標註不同。

== 共同影像特徵與遷移學習
<共同影像特徵與遷移學習>
所有路徑使用相同的 $224 times 224$ RGB 影像與 ImageNet 預訓練
ResNet-18~@he2016deep。
移除原分類層後，殘差卷積層與全域平均池化將影像轉成 512 維向量；這一步是
CNN 擷取影像特徵， 不是將 $224 times 224 times 3$
個像素直接展平成模型輸入。
編碼器參數固定，沒有使用本資料的營養標籤微調； 後續
Ridge、神經網路輸出層與食材模型讀取同一組特徵。
輸入正規化與補邊方式見第~@sec:data~節。
固定特徵讓後續比較集中在預測頭及營養組合方式， 也避免各方法重複訓練整個
CNN。

#figure(image("figures/resnet18_tensor_architecture.png", width: 85.0%),
  caption: [
    本研究固定 ResNet-18
    特徵與三條下游預測路徑的示意；圖中食材支路為早期 Ridge
    版本，後續補充 NN
    預測頭，見第~@sec:ingredient-nn-design~節。此圖並非原 Nutrition5k
    論文網路的直接重現。
  ]
)
<fig:architecture>

== 直接預測模型
<直接預測模型>
直接路徑以 $bold(x)_i$ 預測整餐四項營養：
$ hat(bold(y))_i^("D") = [f_("D")(bold(x)_i)]_+. $<eq:direct-head>
其中 $[dot.op]_+$ 對向量逐項取非負值。 基本統計模型為多輸出
Ridge：訓練資料的 512 維特徵 先以該次訓練部分的平均值與標準差標準化，
再以平方誤差加 $L_2$ 係數懲罰擬合四個目標。
截距不受懲罰；各驗證餐點的特徵只套用訓練所得的尺度。

延伸實驗將 $f_(upright(D))$ 換成小型全連接神經網路， 但仍從相同的 512
維固定特徵直接輸出四個值。 網路的隱藏層使用線性變換與 ReLU；
是否加入第二層、Dropout 及正則化強度由對應實驗設定。
因此「直接預測」描述的是輸出結構， Ridge
與神經網路是此結構的兩種預測頭。

== 營養密度與整餐重量分解模型
<營養密度與整餐重量分解模型>
分解路徑先預測總重量及四項每克營養， 再以兩者乘積得到整餐預測：
$ (hat(m)_i, hat(bold(q))_i) = [f_("M")(bold(x)_i)]_+, quad hat(y)_(i k)^("M") = hat(m)_i hat(q)_(i k), quad k = 1, dots.h, 4. $<eq:mass-density-head>
訓練時的密度標籤由 $q_(i k) = y_(i k)\/m_i$ 計算，
只使用訓練餐點的真實重量與營養。 基本模型以多輸出 Ridge
同時回歸一項重量與四項密度； 延伸神經網路也輸出相同五個中間量。
輸出先逐項截為非負，再相乘； 驗證或測試時不以真實重量代入預測式。

令 $hat(m)_i$ 與 $hat(q)_(i k)$ 為截為非負後的預測值，
重量與密度的誤差分別為 $Delta m_i = hat(m)_i - m_i$ 與
$Delta q_(i k) = hat(q)_(i k) - q_(i k)$，則
$ hat(y)_(i k) - y_(i k) = q_(i k) Delta m_i + m_i Delta q_(i k) + Delta m_i Delta q_(i k) . $<eq:mass-density-error>
此恆等式區分重量、密度及交互作用造成的營養誤差，
適用於分析分解模型，不能只憑中間量較準就推論最終乘積較準。

== 食材辨識與重量估計推論鏈
<食材辨識與重量估計推論鏈>
食材鏈先對每種食材建立二元 Logistic 模型， 由影像特徵估計存在機率
$p_(i j) = P(a_(i j) = 1 | bold(x)_i)$。
訓練部分若某食材全為缺席或全為出現，
則以該部分決定的常數機率替代無法擬合的分類器。 原版鏈把
$bold(x)_i$ 與 $bold(p)_i$ 串接， 交由多輸出 Ridge
估計 $J$ 個食材重量； 負值截成零，訓練部分從未出現的食材亦固定為零。
最後按食材字典加總：
$ hat(w)_(i j) = [g_j(bold(x)_i, bold(p)_i)]_+, quad hat(y)_(i k)^("C") = sum_(j = 1)^J hat(w)_(i j) c_(j k). $<eq:ingredient-chain>
此處存在機率是重量迴歸的輸入，
原版鏈並未再用機率乘重量，也沒有硬性存在門檻。
因此缺席食材仍可能得到正重量，需在結果中檢查累加偏差。

為避免重量模型在訓練時看到由同一餐點標籤擬合出的分類結果，
每個外層訓練部分再依群組分成內層折，
產生該部分餐點的折外食材機率作重量模型輸入；
外層驗證餐點的機率則由未看過該外層群組的分類器產生。

=== 以食材比例分配總重及 NN 擴充
<sec:ingredient-nn-design>
後續將逐食材重量回歸改為比例與總重的分解。 訓練比例為
$s_(i j) = w_(i j)\/sum_h w_(i h)$； 以
$[bold(x)_i, bold(p)_i]$ 預測各食材比例， 以
$bold(x)_i$ 另行預測整餐總重。
比例分數截為非負，將訓練未見食材設為零，再正規化為和等於一；
若整列為零，使用該訓練部分的平均食材比例。 最後分配重量並查表加總：
$ hat(w)_(i j) = hat(m)_i hat(s)_(i j), quad hat(y)_(i k)^("C") = hat(m)_i sum_(j = 1)^J hat(s)_(i j) c_(j k), quad sum_j hat(s)_(i j) = 1. $<eq:ingredient-share-chain>
比例以食材重量總和定義；總重預測則使用原整餐重量標註，
兩者可能有標註差異，不在前處理中強制改寫。

此比例鏈分別使用 Ridge 與 NN 預測頭。 兩版共用 Logistic
所預測的食材機率及相同營養表， 僅替換比例、總重的回歸階段。 因此「NN
食材鏈」是 Logistic＋NN，並非所有階段皆為神經網路。 分類器的
cross-fitting 與外層驗證安排沿用前述程序。

== 統計學習比較方法
<統計學習比較方法>
直接與分解兩條路徑各有 Ridge 版本，
並可在相同固定特徵上比較神經網路預測頭； 原版食材鏈為 Logistic 分類加
Ridge 重量估計， 後續比例鏈另補齊 Logistic＋Ridge 與 Logistic＋NN 兩版。
Ridge 的正則化係數及神經網路設定只在訓練部分選擇，
標準化器亦只對各次擬合的訓練部分估計。 核心三路比較使用相同餐點
ID、固定群組驗證折、 四項最終營養目標與共同的 MAE、RMSE；
神經網路延伸實驗的重複驗證與損失比較另行標示，
不把不同彙整方式的數字當成同一張比較表。

這是完整預測方法的比較：分解路徑額外使用整餐重量，
食材鏈額外使用食材存在與重量標註。 即使輸入影像和最終評估指標一致，
成績差異也不能單獨歸因於架構， 更不能視為相同中間標註成本下的因果效果。
官方測試資料不得用來選模型； 日期群組只是餐盤相依性的代理而非真實系列
ID。 具體切分、選參與評估程序於第~@sec:experiments~節說明。

= 實驗設計
<sec:experiments>
本章依研究問題安排三層證據。首先以固定影像特徵比較四個主要模型，
並在模型設定完成後進行一次保留測試；其次只在訓練資料內比較 直接與分解
NN，以及損失、正則化等設計；最後檢查重量、密度與食材鏈的誤差。
表~@tab:experiment-evidence 標明各分析使用的資料，
避免將不同階段的數字視為同一次實驗。

#figure(table(
  columns: (auto, 1fr, 1fr), stroke: none, inset: 5pt,
  table.header([分析], [使用資料與程序], [回答的問題]),
  table.hline(),
  [主要模型評估], [訓練側五折選模；凍結後測試 506 筆], [四個指定模型在保留測試集的預測誤差。],
  [方法及設計對照], [2,753 筆訓練資料的固定或重複分組五折], [直接與分解、損失及正則化設定的差異。],
  [食材鏈回歸頭補充], [原五折、三種子、固定 100 epochs；不重評 test], [三條路徑的 Ridge／NN 固定設定對照。],
  [中間步驟診斷], [測試集真值替換；訓練側食材鏈折外預測], [重量、密度與食材重量造成的誤差線索。],
  table.hline(),
), caption: [本研究各項分析的資料與用途。], kind: table)
<tab:experiment-evidence>
== 共用資料與比較對象
<共用資料與比較對象>
所有方法均使用 $224 times 224$ RGB 影像， 經固定的預訓練 ResNet-18 取得
$512$ 維特徵。 訓練資料共 $2\,753$ 筆，依 $79$ 個近似群組分成五折；
同一群組不跨折，原五折筆數為 $552$、$549$、$551$、$551$、$550$。
各模型均依餐點編號對齊資料；輸入與目標的標準化尺度
只由當次訓練部分估計。

表~@tab:experiment-models 列出主要四模型及後續兩種食材比例鏈。
直接方法預測四項整餐營養；分解方法先預測總重與
四項每克營養，再相乘為整餐營養。 Ridge 與 NN
共用影像特徵，但使用不同預測頭。 圖~@fig:architecture 同時示意 NN
及後續食材延伸路徑。

#figure(table(
  columns: (auto, auto, 1fr), stroke: none, inset: 5pt,
  table.header([模型], [預測頭], [輸出與計算方式]),
  table.hline(),
  [直接 Ridge], [Ridge 迴歸], [直接預測四項整餐營養。],
  [分解 Ridge], [Ridge 迴歸], [預測總重與四項每克營養，再相乘。],
  [直接 NN], [全連接網路], [直接預測四項整餐營養。],
  [分解 NN], [全連接網路], [預測總重與四項每克營養，再相乘。],
  [Ridge 食材鏈], [Logistic＋Ridge], [共用食材機率，Ridge 估計比例與總重，再查表加總。],
  [NN 食材鏈], [Logistic＋NN], [共用食材機率，NN 估計比例與總重，再查表加總。],
  table.hline(),
), caption: [三條預測路徑與兩種回歸頭。前四組為首次保留測試的主要模型，食材鏈兩版為後續訓練資料補充對照。], kind: table)
<tab:experiment-models>
直接方法將負的整餐預測截為零；分解方法先將預測重量與密度
截為非負，再相乘。正式成績均使用模型預測的中間量。
分解方法另用真實整餐重量作訓練監督；食材鏈還使用
食材種類與重量標註。因此後續比較的是完整預測方法，
不能把差異全解讀為網路架構的效果。

== 主要模型的選擇與保留測試
<主要模型的選擇與保留測試>
四個主要模型先在訓練資料上採外層五折、內層四折的
分組巢狀驗證。每次保留一個外層折， 僅以其餘資料做內層選參及 NN 的 early
stopping； 輸入、目標尺度也只在對應訓練列擬合。
以式~@eq:experiment-score
的四項營養標準化 MAE 選設定。 各候選的全外層訓練重訓輪數，取四個內層最佳
epoch 的中位數四捨五入；外層標註不參與當折選參。

Ridge 從第一輪八個 $alpha$ 候選，擴充至 $15$ 個， 涵蓋 $0.01$ 至
$100\,000$；新增的七個候選為
$300$、$600$、$2\,000$、$3\,000$、$6\,000$、 $20\,000$ 與 $30\,000$。
直接與分解方法分別選擇 $alpha$。 NN 第一輪比較單層 $64$ 或 $128$
節點與兩種 weight decay；
第二輪保留原候選，再加入正則化、學習率與兩層網路設定，
形成表~@tab:experiment-nn-grid 的 $16$ 組。

#figure(table(
  columns: (auto, 1fr, auto, auto, auto, auto), stroke: none, inset: 3pt,
  table.header([群組], [隱藏層], [學習率], [weight decay], [Dropout], [組數]),
  table.hline(),
  [初始單層], [64 或 128], [0.001], [0.001, 0.01], [0], [4],
  [較強正則化], [64 或 128], [0.001], [0.03, 0.1], [0], [4],
  [較小學習率], [64 或 128], [0.0003], [0.01, 0.1], [0], [4],
  [兩層網路], [128→64 或 256→64], [0.001], [0.01], [0, 0.2], [4],
  table.hline(),
), caption: [第二輪 NN 搜尋的候選群組。], kind: table)
<tab:experiment-nn-grid>
首次保留測試的四個模型，均先依上述訓練側程序確定設定， 再以全部 $2\,753$
筆訓練資料重擬合並保存； 完成後才讀取官方測試集 $506$
筆並一次報告全部四模型。 測試結果不回流至本輪參數或模型選擇。
後續損失、正則化與食材鏈選參實驗雖受已看過測試結果
的研究歷程影響，但各自只使用原訓練資料選模與評估。

== 評估指標與彙整方式
<評估指標與彙整方式>
令 $y_(i j)$ 與 $hat(y)_(i j)$ 為第 $i$ 餐、第 $j$ 項營養的
真值與預測值，$n$ 為評估餐數。對每項營養報告
$ "MAE"_j & = 1 / n sum_(i = 1)^n\|hat(y)_(i j) - y_(i j)\|\,\
"RMSE"_j & = sqrt(1 / n sum_(i = 1)^n\(hat(y)_(i j) - y_(i j)\)^2) . $
熱量單位為 kcal，其餘脂肪、碳水與蛋白質為 g。 MAE 表示平均絕對偏差，RMSE
對大誤差較敏感。

選參與跨營養的主要指標為
$ S = 1 / 4 sum_(j = 1)^4 "MAE"_j / s_j\, $<eq:experiment-score> 其中
$s_j$ 是當次訓練列第 $j$ 項整餐營養的標準差； 若為零則以 $1$
代替。此分數使四項營養等權， 重量誤差另外診斷，不納入主要分數。

單次固定五折的 MAE 由全部折外預測彙整； RMSE 先彙整平方誤差再開根號。
重複五次五折的配對分析，則先對每折的三個初始化分數 取平均，再將 $25$
個外層折等權平均。 後者不是三模型預測的集成，也不是 $75$ 個獨立資料點；
兩種彙整方式不混成同一張成績表。

== 訓練資料內的補充對照
<訓練資料內的補充對照>
補充實驗按「定位泛化落差、改進訓練、比較方法、診斷食材鏈」
的順序進行，均不產生新的保留測試成績。

==== 學習曲線與資料量。
<學習曲線與資料量>
先固定單層 $128$、兩層 $128 arrow.r 64$、加入 Dropout $0.2$，
以及較弱或較強 weight decay，觀察第 $20$ 與 $100$ epoch
的訓練與外層驗證誤差；此診斷固定訓練 $100$ epoch，
不依外層曲線挑選停止輪數。
資料量曲線用相同參照設定，分別使用外層訓練池約
$25 %$、$50 %$、$75 %$、$100 %$ 的資料， 外層驗證部分維持不變。

==== 正則化及損失。
<正則化及損失>
局部對照以 $256 arrow.r 64$ 隱藏層、ReLU、Adam、 learning rate
$0.001$、batch size $256$、 最多 $200$ epoch、early stopping patience
$20$ 為共同基準。 直接 NN 輸出四維，分解 NN 輸出五維。
表~@tab:experiment-regularization 每組只調一項正則化設定；
各候選依自己的內層結果決定停止輪數，
固定的是選模規則，而非實際訓練輪數。

#figure(
  align(center)[#table(
    columns: 3,
    align: (left,center,center,),
    table.header([設定], [Dropout], [weight decay],),
    table.hline(),
    [共同基準], [$0.2$], [$0.01$],
    [較低 Dropout], [$0.1$], [$0.01$],
    [較高 Dropout], [$0.3$], [$0.01$],
    [較低 weight decay], [$0.2$], [$0.003$],
    [較高 weight decay], [$0.2$], [$0.03$],
  )]
  , caption: [局部正則化對照。]
  , kind: table
  )
<tab:experiment-regularization>

損失對照保留各模型原本的標準化 MSE， 另加四項最終整餐營養的標準化 MAE，
其權重 $lambda in {0, 0.1, 0.3, 1}$； $lambda = 0$ 即原程序。 直接 NN
的原 MSE 對四項整餐營養計算， 分解 NN 則對總重及四項每克營養計算。
新增的最終營養誤差形式與候選範圍相同。
在相同五次五折、三個初始化及最大搜尋預算下，
分別比較各方法的原損失與內層選 $lambda$ 程序，
再比較兩種方法的整體表現。

==== 旋轉與鏡射擴充三倍訓練影像。
<旋轉與鏡射擴充三倍訓練影像>
本實驗比較原始訓練影像與旋轉、鏡射擴充後的三倍訓練影像。 設某折有 $N$
張訓練原圖，原始組只使用這 $N$ 張影像；
增強組保留全部原圖，另對每張原圖產生一張 $90^compose$ 逆時針旋轉圖
及一張水平鏡射圖，合併為 $3 N$ 張訓練影像，並沿用各原圖的營養標籤。
兩組分別訓練直接 NN 與分解 NN，均固定訓練 $100$ epochs； 隱藏層
$256 arrow.r 64$、Dropout $0.2$、weight decay $0.01$、 learning rate
$0.001$ 與 batch size $256$ 均相同， 損失沿用原 MSE 加最終整餐營養標準化
MAE，權重 $lambda = 1$。 ResNet-18 保持固定，兩組 scaler
均只用相同外層訓練原圖餐點擬合。 先依原餐點分折，再只擴充當折訓練資料；
兩組使用同一批原圖驗證，變換圖不跨入驗證集。
兩方法、兩組資料、原五折與三個種子共 $60$ 次擬合。
三倍指影像筆數，獨立餐點數不變；
本節以相同訓練設定與輪數比較資料擴充效果，驗證不使用推論平均或官方
test。

==== 食材資訊。
<食材資訊>
食材重量鏈比較只使用影像特徵， 與加入預測食材機率兩種輸入。 食材分類採
Logistic $C = 1$，重量回歸採 Ridge $alpha = 1000$。
重量模型訓練所需機率來自外層訓練資料內的交叉預測；
外層驗證機率由該折訓練出的分類器產生。
本對照未為重量階段進行與主要模型相同的完整選參，
因此用於檢查第一版食材鏈，不作純架構因果推論。

==== 食材比例鏈的熱量 RMSE 選參與校準。
<食材比例鏈的熱量-rmse-選參與校準>
原搜尋以四項營養標準化 MAE 選參；後續另改用內層熱量 RMSE，
保留五外四內分組程序，先比較 $C$ 與兩個 Ridge $alpha$ 的 $27$ 組設定，
再分別檢查機率門控、食材 top-$k$，以及總重與比例 $alpha$ 的逐輪細搜。
各外層訓練集合另用內層折外預測擬合熱量的線性校準， 輸出
$max\(a hat(y)_(upright(c a l)) + b\,0\)$；外層驗證真值不參與擬合，
其餘三項營養不校準。這些是逐輪開發的探索，並非單次聯合搜尋；
本輪不讀取官方 test，也未與影像增強合併。

==== 食材比例鏈的影像增強。
<食材比例鏈的影像增強>
在固定比例鏈的後續探索中，另將每張訓練影像作 $90^compose$
逆時針旋轉與水平鏡射，與原圖共三個視角； 固定 ResNet-18
分別抽取特徵，分類器保持 $C = 1$， 總重及食材比例 Ridge 均保持
$alpha = 1000$。 每個變換視角沿用原餐點的標籤與日期代理群組，
同餐及同群組不跨訓練與外層驗證邊界；
食材機率仍只在各外層訓練部分交叉擬合。
推論時另外比較單用原圖，以及原圖、旋轉圖與鏡射圖
各自產生整餐營養預測後取平均；後者不使用驗證或測試真值。
形成「訓練是否增強」與「推論是否平均」的四組對照，
不依官方測試結果挑選旋轉角度或正則化參數。

==== 補齊食材比例鏈的 Ridge／NN 對照。
<補齊食材比例鏈的-ridgenn-對照>
保留原五折、原圖及 Logistic $C = 1$ 的食材機率， 三條 Ridge 路徑均固定
$alpha = 1000$； 食材 NN 的總重網路為
$512 arrow.r 256 arrow.r 64 arrow.r 1$， 比例網路為
$1067 arrow.r 256 arrow.r 64 arrow.r 555$。 沿用 Dropout $0.2$、weight
decay $0.01$、learning rate $0.001$、 batch size
$256$，五折與三種子共新增 $15$ 次聯合擬合。 各次固定訓練 $100$
epochs，驗證僅監看，不作 early stopping 或選最佳 epoch。
輸入、目標尺度與未見食材遮罩均由當折訓練部分建立。 損失設為
$ cal(L)_("C,NN") = 0.5 ell_(m,"MSE") + 0.5 ell_(s,"MSE") + ell_("nutrient,MAE") $<eq:ingredient-nn-loss>
其中前兩項分別為總重與訓練曾出現食材比例的標準化平均平方誤差，
後一項為加總後四項整餐營養的標準化 MAE。
兩個中間任務各占一半權重；此為事前固定的設定，未搜尋其最佳權重。
直接、分解 NN 重用已核對特徵、ID 與設定的原圖 $100$-epoch、 最終 MAE
權重 $lambda = 1$ 結果。 本輪未加入影像增強、未讀
test，亦未新增參數搜尋；
比較完整的預測頭訓練方法，不能將差異完全歸因於非線性或鏈的結構。

== 配對推論與判讀界線
<配對推論與判讀界線>
損失對照的主要比較為「內層選 $lambda$ 程序減去固定
$lambda = 0$」的標準化 MAE。 每折先平均三個初始化，再形成 $J = 25$
個配對差。 重複交叉驗證的訓練集重疊，故參考 Nadeau--Bengio
修正重抽樣方法~@nadeau1999inference， 使用下列近似變異估計：
$ hat(V)(macron(d)) = (1 / J + macron(rho)) s_d^2, quad macron(rho) = 1 / J sum_(ell = 1)^J G_("val",ell) / G_("train",ell) $<eq:experiment-corrected-variance>
其中 $s_d^2$ 為配對差的樣本變異數，$G$ 為該折群組數。 以
$macron(d) plus.minus t_(0.975, J - 1) sqrt(hat(V)\(macron(d)\))$
報告個別近似 $95 %$ 區間及雙側 $p$ 值。
另以影像數比例及只用後四次重新分折作敏感度檢查。

分解模型損失實驗的四項營養與重量共五項次要比較採 Holm 調整； 公平 NN
比較則對原損失架構差、新損失架構差、 直接 NN
的損失差及兩方法改善幅度差共四項對照另作 Holm 調整。
不同對照家族分開處理，顯著門檻為 $0.05$。
以上區間不是同時信賴區間；群組只是相近樣本的代理，
此修正也不能消除先前開發決策的影響。

旋轉／鏡射的補充檢定在檢視學習曲線後提出，屬事後探索。 令 $d_ell$
為同一方法在第 $100$ epoch「三倍影像組減原始組」的驗證誤差差，
每折先平均三個種子，只有 $J = 5$ 個配對差，不能將其當成 $15$
個獨立樣本。 檢定 $H_0 : bb(E)\(d_ell\)= 0$ 對
$H_1 : bb(E)\(d_ell\)eq.not 0$，
沿用式~@eq:experiment-corrected-variance
的近似修正， 以 $t = macron(d)\/sqrt(hat(V)\(macron(d)\))$ 與自由度 $4$
計算雙側 $p$ 值。 本節依資料擴充的報告範圍，對兩種 NN 與兩指標（$S$
與熱量 RMSE） 共四項比較作 Holm 校正~@holm1979simple，以校正後
$p < 0.05$ 判斷。 這是檢視結果後收斂的報告範圍，保留其探索性質。
此為將修正方法延伸至單次分組五折及折內 RMSE 的近似分析，
不保證名目涵蓋率；另以餐點數比例替代群組數比例檢查敏感度。 改善率則以各
seed 先彙整五折、再平均種子的誤差計算：
$ upright("改善率（%）") = 100 frac(E_("original") - E_("augmented"), E_("original")) . $<eq:augmentation-improvement>
正值代表誤差下降；彙整改善率與等權折差的檢定是不同摘要，並不混用。

食材 NN 補充分析另對 $S$ 作三個事後配對比較， 分別以 Ridge 食材鏈、直接
NN 與分解 NN 為對照。 每折先平均三種子，以 $J = 5$、自由度 $4$ 及
式~@eq:experiment-corrected-variance
作近似推論， 三項 $p$ 一起作 Holm 校正；不將三種子視為額外獨立樣本。
此分析與前述 $25$ 折的四項損失對照分屬不同實驗家族，
兩者區間亦皆為個別近似區間。

= 研究結果與討論
<sec:results>
本章先呈現訓練資料內三條路徑的折外比較，
再報告首次保留測試的四模型成績及探索性對照，
最後以中間量及分組誤差說明模型仍在哪些餐點失準。
下文標示「測試」或「折外驗證」，不把後續探索結果 視為新的獨立測試確認。

== 先前調參與食材鏈重設的折外 RMSE
<先前調參與食材鏈重設的折外-rmse>
圖~@fig:results-rmse-tuning 將三條路徑的起始與影像增強前版本 在相同
$2\,753$ 筆訓練餐點及日期代理群組五折下的熱量 折外 RMSE
並列。前兩條路徑是第一輪設定與保留測試前凍結的
最終採用參數；食材鏈則由直接估計各食材重量，改為估計食材比例
再乘預測總重。後者是架構與重量分配方式的變更，不能稱作單純調參。

#figure(image("figures/rmse_history.png", width: 96.0%),
  caption: [
    先前起始與改進版本的熱量折外 RMSE，作為調參歷程。食材鏈仍為
    Logistic＋Ridge，其改版包含比例與總重分配的架構更動；本圖不包含後續
    NN 食材鏈。
  ]
)
<fig:results-rmse-tuning>

分解 NN 的熱量 RMSE 由 $146.60$ 降為 $140.95$ kcal， 減少 $5.65$
kcal，約 $3.85 %$；直接 NN 則由 $132.7906$ 變為 $132.7879$
kcal，四捨五入後均為 $132.79$，可視為近乎持平。 分解 NN 的脂肪與碳水
RMSE 也下降，但蛋白質由 $14.05$ 略增為 $14.06$
g，因此不能說所有預測項目全面改善。
這是已用訓練資料進行選參後的折外描述，並非獨立測試結果。 食材鏈的熱量
RMSE 由 $261.01$ 降至 $141.93$ kcal。

== 食材比例鏈的巢狀參數搜尋
<食材比例鏈的巢狀參數搜尋>
另以相同的五個外層日期群組折，對食材比例鏈進行四折內層選參。
每個外層折搜尋食材存在分類器的 $C in {0.1, 1, 10}$、 總重 Ridge 的
$alpha in {100, 1000, 10000}$，以及 食材比例 Ridge 的
$alpha in {100, 1000, 10000}$，共 $27$ 組。
內層以當次訓練資料標準差縮放後的四項整餐營養 MAE 選參；
食材存在機率在各內層訓練集合再以三折交叉擬合，
不使用內層驗證或外層驗證的食材真值訓練其對應預測器。 五個外層折均選
$C = 0.1$ 與總重 $alpha = 1000$； 食材比例的 $alpha$ 有三折選
$1000$、兩折選 $10000$。

#figure(
  align(center)[#table(
    columns: 3,
    align: (left,right,right,),
    table.header([版本], [MAE（kcal）], [RMSE（kcal）],),
    table.hline(),
    [固定設定], [105.64], [141.93],
    [五外四內選參], [105.72], [141.74],
  )]
  , caption: [食材比例鏈固定設定與巢狀選參的訓練資料折外熱量誤差（$n = 2\,753$）。]
  , kind: table
  )
<tab:ingredient-tuning>

選參版 RMSE 僅減少 $0.19$ kcal（約 $0.13 %$）， MAE 則增加約 $0.08$
kcal；五折中有一折的熱量 RMSE 增加約 $3.87$
kcal。因此本次搜尋未顯示穩定且實質的增益，
主圖仍保留固定設定版。這項搜尋是在先前測試結果已被檢視後進行，
且該輪未評估食材鏈的官方測試成績；不能視為獨立的最終確認。

== 以熱量 RMSE 選參及折內校準的後續探索
<以熱量-rmse-選參及折內校準的後續探索>
表~@tab:ingredient-rmse-exploration 與前節的四項營養 MAE 選參不同，
改以內層熱量 RMSE 選參。所有數值均由同一批 $2\,753$ 筆訓練餐點的
五折折外預測彙整；校準係數僅由各外層訓練集合的內層折外預測估計。

#figure(
  align(center)[#table(
    columns: 3,
    align: (left,right,right,),
    table.header([設定], [未校準 RMSE], [校準後 RMSE],),
    table.hline(),
    [固定設定], [141.93], [---],
    [$27$ 組 RMSE 選參], [141.86], [139.86],
    [食材機率門控 $gamma$], [142.10], [140.09],
    [食材 top-$k$ 搜尋], [141.87], [140.48],
    [總重 $alpha$ 細搜], [141.74], [139.94],
    [總重後比例 $alpha$ 逐輪細搜], [141.00], [139.13],
  )]
  , caption: [食材比例鏈的後續熱量 RMSE
  探索（kcal；越低越好）。校準只調整熱量，未與影像增強合併。]
  , kind: table
  )
<tab:ingredient-rmse-exploration>

最後一輪未校準 RMSE 為 $141.00$ kcal，較固定設定降低 $0.93$ kcal；
校準另降低 $1.86$ kcal，得到 $139.13$ kcal，對應 MAE 為 $99.82$ kcal。
因此相對固定設定的約 $2.80$ kcal 改善不能全部歸因於參數細搜。 門控與
top-$k$ 未優於初始 RMSE 搜尋；本次亦無證據顯示食材鏈穩定勝過 NN。
由於後一輪沿用前輪所選設定，且多輪嘗試可能產生選擇偏差，
這些結果僅作後續開發紀錄，不能視為新的獨立測試確認。

== 首次保留測試：四個主要模型
<首次保留測試四個主要模型>
四模型均在讀取測試結果前確定。 表~@tab:results-test 列出全部 $506$
筆測試資料的四項 MAE。 分解 NN 在這一次測試的四項誤差均為表中最低；
其熱量 MAE 為 $81.18$ kcal，直接 NN 為 $84.13$ kcal， 差約 $2.95$ kcal。

#figure(
  align(center)[#table(
    columns: 5,
    align: (left,right,right,right,right,),
    table.header([模型], [熱量（kcal）], [脂肪（g）], [碳水（g）], [蛋白質（g）],),
    table.hline(),
    [直接 Ridge], [84.94], [6.33], [8.17], [8.79],
    [直接 NN], [84.13], [5.92], [7.68], [8.07],
    [分解 Ridge], [94.30], [7.11], [8.50], [9.11],
    [分解
    NN], [#strong[81.18]], [#strong[5.85]], [#strong[7.57]], [#strong[8.06]],
  )]
  , caption: [首次保留測試集的四項整餐營養 MAE（$n = 506$；越低越好）。]
  , kind: table
  )
<tab:results-test>

訓練階段原巢狀五折的熱量折外 MAE， 直接 NN 為 $92.74$、分解 NN 為
$97.70$ kcal，排序不同。
折外分數出自各折模型，測試分數則出自全訓練集重擬合模型；
目前測試僅有一次指定初始化，未對兩 NN 的測試差距進行顯著性推論。
因此「本次分解 NN 數值最低」是對測試表的描述， 不是對普遍優越性的證明。
後續新增的 NN 食材鏈未在此首次保留測試評估，故不補入本表。

== 食材比例鏈的旋轉、鏡射與推論平均
<食材比例鏈的旋轉鏡射與推論平均>
表~@tab:ingredient-augmentation 是固定 $C = 1$、 兩個 Ridge
$alpha = 1000$ 的四組對照。訓練影像增強
只複製各訓練折內餐點；驗證與測試資料不進入模型擬合。
「三視角平均」在推論時對原圖、旋轉圖與鏡射圖的
四項營養預測取平均。折外驗證使用原本 $2\,753$ 筆
訓練餐點與同一日期群組五折；test 使用 $506$ 筆官方資料，
但其結果先前已因其他模型被檢視，故此處只是後續探索。

#figure(
  align(center)[#table(
    columns: 5,
    align: (left,right,right,right,right,),
    table.header([設定], [折外 MAE], [折外 RMSE], [test MAE], [test
      RMSE],),
    table.hline(),
    [原訓練、單視角], [105.64], [141.93], [90.05], [119.29],
    [原訓練、三視角平均], [99.62], [135.90], [86.48], [116.30],
    [增強訓練、單視角], [104.97], [140.88], [91.83], [121.17],
    [增強訓練、三視角平均], [99.11], [134.13], [83.09], [109.75],
  )]
  , caption: [食材比例鏈的影像增強與推論平均。折外驗證與已檢視 test
  的熱量誤差，單位 kcal；test 數字不是新的獨立確認。]
  , kind: table
  )
<tab:ingredient-augmentation>

兩者合用的折外 RMSE 相對原固定版下降 $7.80$ kcal， 約
$5.50 %$，五個外層折均下降；但單靠訓練增強只下降 $1.04$ kcal，在已檢視
test 上反而增加 $1.88$ kcal。 原模型單加推論平均便將折外 RMSE 降至
$135.90$ kcal； 在此基礎上再做訓練增強，額外下降 $1.77$ kcal，
五折中有一折反而升高。因此大部分可見收益來自推論平均，
不宜把合用版本的改善全歸因於訓練資料擴充。 test 的 $109.75$ kcal
是後續探索數值，不與首次四模型 測試結果合併為預先固定的主要模型排名。

== 原始影像與三倍增強影像的 NN 比較
<sec:nn-augmentation>
本節比較以 $N$ 張原始影像訓練，與保留原圖再加入旋轉、鏡射圖、 共 $3 N$
張影像訓練的預測表現。 兩組採相同模型設定，皆訓練 $100$
epochs，並在相同原圖驗證餐點上評估。 表~@tab:nn-augmentation-epochs 為第
$100$ epoch 的五折折外誤差。 直接與分解 NN 的 $S$ 分別降低約
$2.05 %$、$2.94 %$， 熱量 RMSE 分別降低約 $0.59 %$、$1.00 %$。
但四項差異經 Holm 校正後均未達 $0.05$ 門檻。 其中分解 NN 的 $S$ 未校正
$p = 0.0370$，四項校正後為 $0.1481$，
故本次三倍影像組有數值改善，尚無多重校正後的顯著證據。

#figure(
  align(center)[#table(
    columns: 6,
    align: (left,left,right,right,right,right,),
    table.header([模型], [指標], [原始 $N$ 張], [增強 $3 N$
      張], [改善率（%）], [Holm $p$],),
    table.hline(),
    [直接 NN], [$S$], [0.4614], [0.4520], [2.05], [0.5147],
    [分解 NN], [$S$], [0.4645], [0.4509], [2.94], [0.1481],
    [直接 NN], [熱量 RMSE], [132.93], [132.14], [0.59], [1.0000],
    [分解 NN], [熱量 RMSE], [134.76], [133.41], [1.00], [1.0000],
  )]
  , caption: [原始 $N$ 張與增強 $3 N$ 張訓練影像的折外比較，兩組均訓練
  $100$ epochs。$S$ 為四項營養標準化 MAE；熱量 RMSE 單位為
  kcal。改善率依式~@eq:augmentation-improvement；$p$
  對本表四項比較作 Holm 校正。]
  , kind: table
  )
<tab:nn-augmentation-epochs>

#figure(image("figures/nn_tripled_data_inference.png"),
  caption: [
    增強 $3 N$ 張減原始 $N$ 張影像組的五折配對平均差與個別近似 $95 %$
    區間；兩組均訓練 $100$
    epochs，負值有利於增強。區間不是同時區間，顯著性依四項 Holm 校正的
    $p$ 值判斷。
  ]
)
<fig:nn-augmentation-inference>

因此本輪可說：將訓練影像擴充為三倍後，兩種 NN 的驗證誤差均有小幅下降，
但尚未通過本節四項比較的顯著性門檻，亦未證明分解方法勝過直接 NN。
三倍影像來自既有餐點的變換，並未新增獨立餐點；
本節呈現的是固定訓練程序下的資料擴充效果。
本輪僅有單次分組五折，且是在先前資料開發後追加檢定，
四項校正無法消除跨輪探索的選擇影響，仍需新的未見資料確認。

== 三條路徑的 Ridge／NN 固定設定對照
<sec:results-six-models>
表~@tab:results-three-paths 補齊直接、分解與食材比例鏈 各自的 Ridge／NN
版本。六組均使用原五折、相同 $2\,753$ 筆餐點 與原圖特徵；Ridge 固定
$alpha = 1000$，NN 固定 $100$ epochs，
不與前述巢狀選參、校準或影像增強版混為同一組設定。 食材鏈兩版共用
Logistic 的預測機率；NN 額外使用
式~@eq:ingredient-nn-loss
的聯合損失。

#figure(table(
  columns: (1fr, auto, auto, auto, auto, auto, auto), stroke: none, inset: 3pt,
  table.header([方法], [$S$], [熱量 MAE], [熱量 RMSE], [脂肪 MAE], [碳水 MAE], [蛋白質 MAE]),
  table.hline(),
  [直接 Ridge], [0.4922], [96.19], [134.17], [6.75], [8.61], [9.27],
  [分解 Ridge], [0.5524], [113.46], [158.21], [8.24], [9.21], [9.47],
  [Ridge 食材鏈], [0.5358], [105.64], [141.93], [7.43], [9.68], [9.49],
  [直接 NN], [0.4615], [91.00], [*132.93*], [*6.26*], [*8.09*], [8.70],
  [分解 NN], [0.4645], [91.82], [134.76], [6.36], [8.18], [8.59],
  [NN 食材鏈], [*0.4576*], [*90.44*], [134.95], [*6.26*], [8.17], [*8.33*],
  table.hline(),
), caption: [三條路徑與兩種回歸頭的固定設定折外比較（$n=2,753$）。熱量單位 kcal，其餘營養為 g；越低越好。], kind: table)
<tab:results-three-paths>
#block[
註：兩版食材鏈的分類器均為 Logistic。 $S$
先以當折訓練營養標準差計分，再等權平均五折與三種子； MAE／RMSE
先各種子合併五折餐點計算，再平均種子。 脂肪 MAE
兩個粗體值僅為四捨五入後相同。

]
#figure(image("figures/comparison_method.png", width: 96.0%),
  caption: [
    六組固定設定的熱量折外 RMSE。三條路徑各比較 Ridge 與 NN
    回歸頭；食材分類仍共用
    Logistic。此為原圖、原五折的探索性對照，不是首次保留測試或同預算的最佳模型搜尋。
  ]
)
<fig:results-six-models>

NN 食材鏈相對 Ridge 食材鏈的 $S$ 由 $0.5358$ 降至 $0.4576$， 改善約
$14.58 %$；熱量 MAE／RMSE 由 $105.64\/141.93$ 降至 $90.44\/134.95$
kcal。 其 $S$ 雖略低於直接與分解 NN，熱量 RMSE 仍由直接 NN 最低，
故沒有單一方法在全部指標都最好。 圖~@fig:results-ingredient-curves
顯示固定輪數下的訓練與驗證趨勢； 模型依計畫使用第 $100$
輪，未依曲線最低點改選結果。

#figure(image("figures/ingredient_nn_learning_curves.png"),
  caption: [
    食材 NN
    的訓練／驗證曲線。粗線平均五折與三種子，細線為各折的種子平均，虛線為固定
    Ridge 食材鏈的平均折驗證誤差。驗證僅監看，不參與反向傳播或選輪數。
  ]
)
<fig:results-ingredient-curves>

#figure(
  align(center)[#table(
    columns: 5,
    align: (left,right,right,right,right,),
    [比較對象], [改善率（%）], [], [], [],
    [折數], [], [], [], [],
    [近似 $95 %$ 區間], [Holm $p$], [], [], [],
    [Ridge
    食材鏈], [14.58], [$5/5$], [$[-0.1125, -0.0438]$], [0.0096],
    [直接 NN], [0.83], [$4/5$], [$[-0.0148, 0.0072]$], [0.6965],
    [分解 NN], [1.48], [$3/5$], [$[-0.0249, 0.0111]$], [0.6965],
  )]
  , caption: [NN 食材鏈相對三個比較模型的 $S$
  配對差。每折先平均種子，五個折差作近似修正推論；三項 $p$ 一起作 Holm
  校正。]
  , kind: table
  )
<tab:ingredient-head-inference>

#figure(image("figures/paired_ingredient_inference.png"),
  caption: [
    NN 食材鏈的三項事後配對對照，差值為 NN 食材鏈減比較模型。負值有利 NN
    食材鏈；橫線是個別近似 $95 %$
    區間，並非同時區間。此圖使用原五折，與後述 $25$ 折損失比較不同。
  ]
)
<fig:results-ingredient-inference>

表~@tab:ingredient-head-inference 的近似分析支持 NN 食材鏈 較固定 Ridge
食材鏈改善，但不足以支持其優於直接或分解 NN，
也沒有證明三者等效。這是已反覆使用訓練資料後的探索；
新增食材鏈未接受與先前方法相同規模的巢狀搜尋，
且額外食材標註、損失與參數量均有不同，不能稱為純架構因果效果。

== 直接與分解 NN 的重複驗證損失對照
<直接與分解-nn-的重複驗證損失對照>
表~@tab:results-aligned
單獨列出相同特徵、隱藏層、切分、初始化及搜尋預算下
五次五折的成績。此表每折先平均三個初始化， 再對 $25$
折等權平均，與表~@tab:results-test 的測試資料 及彙整方式不同。

#figure(
  align(center)[#table(
    columns: 3,
    align: (left,center,center,),
    table.header([方法], [原 MSE 損失], [加入整餐營養 MAE 損失],),
    table.hline(),
    [直接 NN], [0.4744], [#strong[0.4655]],
    [分解 NN], [0.4869], [0.4662],
  )]
  , caption: [公平 NN 對照的訓練資料折外分數；四項營養標準化
  MAE，越低越好。]
  , kind: table
  )
<tab:results-aligned>

新增損失後，兩方法平均分數都下降， 分解與直接的差距由約 $0.0126$ 縮至
$0.0007$。 調整後「分解減直接」的配對平均差為 $+ 0.0007$， 個別近似
$95 %$ 區間為 $[-0.0068, 0.0083]$， 四項預定對照的 Holm 調整後
$p = 0.8406$。

#figure(image("figures/paired_architecture_inference.png", height: 36.0%, width: 90.0%),
  caption: [
    訓練資料五次五折的四項預定配對對照。 點與橫線為平均差及個別近似
    $95 %$ 區間； 圖中 $p$ 值經四對照 Holm 調整，區間並非同時區間。
  ]
)
<fig:results-paired>

此探索性分析沒有提供分解 NN 優於直接 NN 的足夠證據，
亦沒有證明兩者等效；分解方法另用重量標註，
比較的是完整方法而非純架構效果。 新食材 NN
只完成原五折，未加入此五次五折的損失搜尋， 故不將其固定 $100$-epoch
成績填入表~@tab:results-aligned。

== 哪些設計改變了折外誤差
<哪些設計改變了折外誤差>
表~@tab:results-ablations 將三種補充對照分開呈現。
它們使用不同模型與評估程序，數值應在各列自身的對照內閱讀，
不能跨列選取最低數字作為共同排名。

#figure(table(
  columns: (1.3fr, auto, auto, 1fr), stroke: none, inset: 4pt,
  table.header([對照], [原設定], [比較設定], [比較意義]),
  table.hline(),
  [分解 NN：原 MSE／內層選最終營養損失], [97.08], [91.94], [原固定五折、三初始化平均。],
  [直接 NN：固定正則化／較弱 weight decay], [92.38], [91.54], [原固定五折、三初始化平均。],
  [食材鏈：僅影像／另加預測食材機率], [171.10], [200.20], [第一版重量模型、固定五折。],
  table.hline(),
), caption: [訓練資料內補充對照的重點數字；各列均為熱量折外 MAE（kcal）。], kind: table)
<tab:results-ablations>
分解 NN 加入最終營養損失後，原固定五折的 四項營養標準化 MAE 由 $0.4881$
降為 $0.4660$。 另在五次五折的配對分析中，
「內層選權重減原損失」的平均差為 $- 0.0207$， 個別近似 $95 %$ 區間
$[-0.0316, -0.0097]$。 這支持本次訓練側分解模型的改善，
但不表示它優於同樣調整損失的直接 NN。

正則化的部分固定候選出現小幅改善， 但直接 NN 的完整內層選參程序為
$92.63$ kcal， 高於固定基準的 $92.38$ kcal； 不能事後只挑外層最低的
$91.54$ kcal 宣稱選參已有穩定收益。 固定輪數診斷另顯示，加入 Dropout
後的驗證熱量誤差下降， 但較強 weight decay 不一定有效；
增加訓練資料量時，本次觀察到驗證誤差下降。
這些診斷沒有重新產生官方測試成績。

食材鏈加入預測食材機率後，熱量與總重折外 MAE 分別由 $171.10$ 升至
$200.20$ kcal、 由 $130.60$ 升至 $154.39$ g。
在這個初步重量回歸設定下，額外機率未改善結果；
這不代表食材資訊在其他建模方式下沒有價值。

== 誤差集中在哪些中間步驟與餐點
<誤差集中在哪些中間步驟與餐點>
測試集的分解 NN 總重 MAE 為 $49.20$ g， 每克熱量密度 MAE 為 $0.393$
kcal/g。
依式~@eq:mass-density-error，
整餐熱量誤差可拆為重量、密度與兩者交互項；
此為代數恆等式，不代表三項具有獨立的因果效果。
重量與密度的單位不同，不能直接比較兩個 MAE 的數值大小。
僅在診斷時以真實重量替換預測重量， 熱量 MAE 由 $81.18$ 降至 $62.60$
kcal； 以真實密度替換則降至 $70.12$ kcal。
這些真值替換不可部署，兩項改善也不可相加為獨立因果貢獻；
它們提示重量估計值得優先檢查。

用訓練集四分位數預先固定分組門檻， 高熱量測試餐（$> 376.53$
kcal，$n = 121$）的 直接／分解 NN 熱量 MAE 為 $155.54$／$134.99$ kcal，
平均有號誤差為 $- 105.22$／$- 86.02$ kcal。 低熱量組（$lt.eq 81.95$
kcal，$n = 137$）則有高估傾向。 預測值向中間集中，使整體 MAE
掩蓋高熱量餐的較大誤差。

#figure(image("figures/test_nn_residuals.png", width: 96.0%),
  caption: [
    首次保留測試中兩種 NN 的熱量有號誤差（預測減真實）。
    每點代表一份測試餐點；垂直虛線為訓練集熱量 Q3 $376.53$
    kcal，水平線表示零誤差。
  ]
)
<fig:results-residuals>

#figure(image("figures/oof_nn_residuals.png"),
  caption: [
    三種 NN 路徑在原五折 $2\,753$ 筆訓練餐點的折外熱量殘差。
    每點使用同一餐點的三種子平均預測；僅作視覺診斷，
    並非表~@tab:results-three-paths 的逐種子 RMSE 彙整。 此圖與前圖的
    $506$ 筆測試資料不同，垂直虛線均為訓練熱量 Q3。
  ]
)
<fig:results-oof-residuals>

食材鏈的折外診斷與上述測試診斷分屬不同資料。
加入食材機率的第一版，平均每餐仍對缺席食材分配 $293.80$
g；正重量累加使總重高估， 是 $200.20$ kcal 熱量折外 MAE 的重要線索。
目前尚未以介入實驗確認單一成因。

== 綜合討論與限制
<綜合討論與限制>
本研究的直接與分解 NN 在相同補充比較條件下表現接近；
分解方法提供可檢查的重量與密度，但本次配對分析
沒有證明其最終營養準確度較高。 首次保留測試中的分解 NN 數值最低，
與訓練側折外排序不同，故應同時報告兩者， 不以單一排名取代不確定性討論。

固定 ResNet-18 特徵與資料集拍攝條件，
不等於完整重現原論文或驗證一般手機餐照。
近似日期群組不等於官方餐盤系列，
重複驗證的近似區間亦仰賴群組及修正重抽樣假設。
首次保留測試後的損失、正則化與架構補充分析 均屬探索性訓練資料證據；
若依目前高熱量餐、重量與食材鏈誤差修改模型，
需要新的未見資料確認泛化能力。

= 結論
<sec:conclusion>
== 研究結論
<研究結論>
本研究以固定的 ResNet-18 影像特徵，比較直接預測、
整餐重量與營養密度分解，以及食材重量推論鏈，
探討餐點照片估計熱量、脂肪、碳水化合物與蛋白質的表現。
結果可歸納為以下四點。

+ #strong[四個主要模型均能預測整餐營養，
  但一次測試的排名不足以確定方法優劣。] 在設定凍結後評估的 $506$
  筆測試資料中， 分解 NN 的熱量 MAE 為 $81.18$ kcal， 直接 NN 為 $84.13$
  kcal； 分解 NN 的四項營養 MAE 均為表~@tab:results-test 最低。
  然而，先前巢狀五折的熱量折外 MAE 由直接 NN 較低， 且本次測試未對
  $2.95$ kcal 的差距進行顯著性推論。 因此只能說分解 NN
  在這一次保留測試中數值較低。

+ #strong[分解設計有診斷價值， 尚無充分證據證明其最終預測優於直接方法。]
  在相同特徵、容量與搜尋預算的訓練資料配對比較中，
  加入最終營養損失後，直接與分解 NN 的四項標準化 MAE 分別為 $0.4655$ 與
  $0.4662$； 分解減直接的平均差為 $+ 0.0007$， 個別近似 $95 %$
  區間包含零。 此比較沒有證明分解較好，也不是等效檢定。
  分解模型仍能分別檢查重量與每克營養的誤差，
  提供直接整餐預測所沒有的中間診斷資訊。

+ #strong[參數搜尋改善分解模型的折外熱量 RMSE，
  損失設計與誤差分析提供額外線索。]
  第一輪與最終採用參數在相同日期群組五折下比較， 分解 NN 的熱量 RMSE 由
  $146.60$ 降為 $140.95$ kcal， 約改善 $3.85 %$，直接 NN 則近乎持平。
  這是本研究內部的設定比較，不是與原論文模型在同條件下比較。
  在訓練資料的探索性配對實驗中， 分解 NN 加入最終整餐營養損失後，
  四項標準化 MAE 平均下降 $0.0207$；
  但局部正則化選參沒有穩定優於固定基準，
  第一版食材鏈加入預測食材機率後也未改善熱量誤差。
  後續改以預測食材比例乘整餐總重， 食材鏈的熱量折外 RMSE 由 $261.01$
  降至 $141.93$ kcal； 這是探索性架構更動。後續對分類器與兩個 Ridge 階段
  進行五外四內選參，熱量 RMSE 僅再由 $141.93$ 降至 $141.74$ kcal， MAE
  則由 $105.64$ 升至 $105.72$ kcal，未見明確增益； 另改以熱量 RMSE
  選參並逐輪細搜後，未校準 RMSE 為 $141.00$ kcal， 加上折內熱量校準為
  $139.13$ kcal，顯示改善包含校準效果， 仍需新的未見資料確認。
  另以旋轉、鏡射及三視角推論平均作後續對照， 合用版本的熱量折外 RMSE 為
  $134.13$ kcal， 已檢視 test 的探索性 RMSE 為 $109.75$ kcal；
  單靠訓練增強的 test RMSE 卻較基準升高，
  故不能把改善全部歸因於資料增強或稱為獨立驗證。
  測試資料的真值替換診斷顯示重量與密度誤差都會影響結果，
  且高熱量餐有明顯低估傾向。

+ #strong[補齊 NN 食材鏈後，完整方法比較仍無全面勝出者。]
  原五折、三種子與固定 $100$ epochs 的對照中， NN 食材鏈的 $S$ 為
  $0.4576$，較固定 Ridge 食材鏈改善 $14.58 %$， 三對照探索性 Holm
  $p = 0.0096$。 然而，相對直接與分解 NN 的 $S$ 改善僅為 $0.83 %$ 與
  $1.48 %$， 兩者校正後 $p$ 均為 $0.6965$；直接 NN 的熱量 RMSE 亦較低。
  因此本輪支持改進固定 Ridge 食材鏈，尚未支持食材鏈普遍優於其他 NN。
  新食材鏈沿用既有 NN 設定，未新增巢狀選參或獨立測試。

旋轉／鏡射的 NN 補充實驗比較原始 $N$ 張與增強 $3 N$ 張訓練影像，
兩組均訓練 $100$ epochs。直接與分解 NN 的整體誤差分別改善
$2.05 %$、$2.94 %$，四項 Holm 校正後 $p$ 為 $0.5147$、$0.1481$，
皆未達顯著；熱量 RMSE 的改善亦未達顯著。
因此目前觀察到三倍訓練影像有小幅數值改善，仍需更多證據確認。

上述損失與架構補充對照是在首次測試結果已被檢視後，
只以原訓練資料完成；食材鏈影像增強另對已檢視 test
作探索性描述。兩者都不是新的獨立測試確認。
本研究使用的固定特徵與拍攝條件也不同於一般手機餐照，
因此不把現有數字解讀為其他場景的已驗證準確度。

#bibliography("references.bib", title: [參考文獻])
