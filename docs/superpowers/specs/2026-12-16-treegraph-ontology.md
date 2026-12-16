---
tags: [資料探勘, 期末, ontology]
updated: 2026-12-16
---
# 台灣景觀樹與行道樹 Ontology（v3）

v2（以台科大 23 種為中心）太小，12/16 改成以既有植物資料為主體的領域模型；校園是應用層的一小塊。對應評分 1.1、2.1–2.5。系統怎麼用它見 [[系統設計]]；資料來源實測見 `資料/資料來源調查_擴大範圍.md`。

依 HackMD：**先設計 ontology，再抽取資料**。本文件就是抽取時 LLM 與規則要遵守的規格。

## 1. KG 要回答與發現的問題（評分 1.1）
**領域問題**：台灣城市裡種了大量景觀樹與行道樹，但資料散在四種地方：縣市政府的樹木清冊（在哪、幾棵）、分類名錄（叫什麼、屬於誰）、生態推廣平臺與百科（長什麼樣、何時開花）、校園解說網站（給人看的介紹）。它們彼此命名不一致，也沒有任何一處能回答跨來源的問題。

**要回答的問題**（多跳者標 ★）
1. ★ 台北哪一區的原生行道樹種類最多？
2. ★ 和榕樹同科、而且也在春天開花的行道樹有哪些？種在哪些區？
3. ★ 想在 3 月看到開花的樹，台科大和大安區有哪些可以看？
4. 某種樹是原生、特有還是外來？正確學名是什麼？
5. 茄苳的樹皮和葉子長什麼樣子？（單跳描述題，預期一般 RAG 不輸）

**要發現的知識**
- D1 資料問題：跨來源的命名不一致、官方網站的過時學名、互相矛盾的原生性與位置記錄（由規則與互斥公理查出）
- D2 結構規律：拿掉分類邊後，植物依形態、物候、分布、用途自然分成哪些群？哪些「不同科卻聚在一起」？

## 2. 類別與 is-a 階層（評分 2.1）
```
Thing
├── Taxon                                  dwc:Taxon
│   ├── Order 目 ── Family 科 ── Genus 屬   （分類層級；各層的實例用 parentTaxon 串）
│   ├── Species 種
│   │   └── InfraspecificTaxon 種下（變種、亞種）
│   └── Cultivar 栽培品種                  （墨染櫻；cultivarOf 某 Species）
├── Organism                               dwc:Organism／dsw:IndividualOrganism
│   └── PlantIndividual 一株樹
│       ├── StreetTree 行道樹               （臺北市、新北市清冊）
│       └── CampusTree 校園樹木             （台科大解說網站、全景圖）
├── Place                                  schema:Place
│   ├── AdministrativeArea
│   │   ├── Country ── City 縣市 ── District 行政區
│   ├── Road 路段、Park 公園
│   ├── Campus 校園 ── CampusZone 校園區域
│   └── Scene 全景場景（iStaging 房間）
├── Trait 性狀
│   ├── MorphologicalTrait 形態
│   │   ├── LeafTrait（LeafType 單葉／複葉、LeafArrangement 互生／對生…）
│   │   ├── FlowerTrait（FlowerColor）
│   │   ├── FruitTrait（FruitType 莢果、核果…）
│   │   └── BarkTrait
│   ├── LeafHabit 葉性：Evergreen 常綠 ⊥ Deciduous 落葉 ⊥ SemiDeciduous 半落葉
│   └── GrowthForm 生長型：Tree 喬木、Shrub 灌木、Palm 棕櫚
├── OriginStatus 原生性
│   ├── Native 原生
│   │   └── Endemic 特有（特有必為原生）
│   ├── Naturalized 歸化
│   └── Cultivated 栽培
├── Month 月份（1–12）
├── Use 用途（觀賞、木材、藥用、食用、染料…，SKOS 概念）
├── ConservationStatus 保育等級
├── InformationSource 資料來源              prov:Entity
│   ├── TreeInventory 樹木清冊、TaxonomicChecklist 分類名錄
│   ├── EncyclopediaArticle 百科條目、OfficialPage 官方解說頁
└── DataIssue 資料問題（由規則推論產生）
    ├── NameInconsistency 命名不一致
    ├── OutdatedName 過時學名
    └── SourceConflict 來源互相矛盾
```

**設計理由**（投影片要講）
- **三層分開：物種、個體、地點**。清冊記錄的是「某路段的一株榕樹」，百科描述的是「榕樹這個物種」。分開後，「哪一區有哪些物種」要經過「個體 → 地點 → 上層地點」推出來，這正是多跳查詢與推理的來源。對齊 Darwin Core／Darwin-SW 的 Organism、Occurrence、Taxon 區分。
- **分類層級用實例＋`parentTaxon`，不用子類別**：植物分類會改（樟樹從 *Cinnamomum* 移到 *Camphora*），做成節點才能掛異名與來源；Wikidata 也這樣建模（P171）。真正的 is-a 用在「概念種類」：Endemic ⊂ Native、StreetTree ⊂ PlantIndividual、FlowerTrait ⊂ MorphologicalTrait。
- **原生性做成類別階層**：特有 ⊂ 原生，查「原生」時自動包含特有種；原生、歸化、栽培互斥，用來抓來源矛盾。
- **抽象層次**：分類到「目」為止（往上全是被子植物或裸子植物，不幫助回答問題）；地點到「場景」為止；性狀只建能從文字可靠抽出的種類。
- **資料來源與資料問題也是類別**：每個事實都記得從哪來，GraphRAG 答案可附出處；資料問題由規則產生，是知識發現 D1 的載體。

## 3. 關係與屬性（評分 2.2）
### 來源簡稱
下表「來源」欄用的簡稱：

| 簡稱 | 是什麼 | 怎麼取得 |
|---|---|---|
| 清冊 | 臺北市行道樹及公園樹木清冊（89,713 株，每株有樹種、行政區、路段、胸徑、樹高、座標）、新北市行道樹清冊 | 政府資料開放平臺下載 CSV |
| 校園 | 台科大總務處「校園植物解說專區」網站（23 種，含學名、別名、特徵、種植地點） | 爬網頁 |
| 全景圖標註 | 台科大 8 張 iStaging 全景圖裡看到的植物（組員標註） | 人工標註 |
| TaiCOL | 臺灣物種名錄（正名、異名、科屬目、原生／歸化／栽培、特有、保育等級） | TaiCOL API |
| Wikidata | 跨資料庫識別碼（QID、GBIF、iNat）、用途 | SPARQL 查詢 |
| iNaturalist | 公民科學觀察：台灣開花月份分布、觀察數 | iNaturalist API |
| 平臺 | 林業及自然保育署「臺灣原生樹木推廣及媒合平臺」（133 種原生樹，含生長型、花期、果期、推薦說明） | 平臺網站的查詢介面 |
| 維基 | 中文維基百科物種條目全文 | MediaWiki API |
| LLM 抽取 | 用 LLM 依本 ontology 從維基與平臺的文字抽出性狀，輸出受列舉值限制並附來源句 | 系統的抽取步驟 |
| 推論 | 不是任何來源直接給的，由第 4 節的規則經推理器推出 | owlrl 推理 |
| 網站學名 | 校園網站上寫的學名字串 | 同「校園」 |
| iStaging | 宜臻、子儀做的 VR 導覽裡的熱點連結 | iStaging 編輯器 |

### %%c:jhe0p%%物件關係%%/c:jhe0p U: 這段需要解釋來源分別是什麼，例如清冊和校園、推論、LLM 抽取、平台\n寫簡稱可以，但是需要有一個地方簡稱放對應的說明 | S: 在本表上方加了「來源簡稱」一節，列出每個簡稱是什麼、怎麼取得；第 6 節欄位對應表也沿用同一套簡稱%%

| 關係 | Domain → Range | 特性 | 來源 |
|---|---|---|---|
| parentTaxon | Taxon → Taxon | 遞移 | TaiCOL |
| cultivarOf | Cultivar → Species | | 網站學名 |
| ofSpecies | PlantIndividual → Species | 基數恰好 1 | 清冊、校園 |
| locatedIn | PlantIndividual → Place | 反向 hasIndividual | 清冊（座標、路段） |
| partOf | Place → Place | 遞移 | 清冊（行政區）、校園 |
| occursIn | Species → Place | 由規則推出 | 推論 |
| hasTrait（子屬性 hasLeafType、hasFlowerColor、hasFruitType、hasBark） | Species → Trait | | LLM 抽取 |
| hasLeafHabit | Species → LeafHabit | 基數至多 1 | 平臺、LLM 抽取 |
| hasGrowthForm | Species → GrowthForm | | 平臺 |
| hasOriginStatus | Species → OriginStatus | | TaiCOL |
| floweringIn／fruitingIn | Species → Month | | 平臺、iNaturalist、LLM 抽取 |
| hasUse | Species → Use | | Wikidata P366、LLM 抽取 |
| hasConservationStatus | Species → ConservationStatus | | TaiCOL |
| describedBy | Species → InformationSource | | 每筆來源 |
| assertedBy | 每個三元組（reified）→ InformationSource | | 溯源 |
| aboutEntity | DataIssue → Taxon／PlantIndividual | | 推論 |
| depictedIn | CampusTree → Scene | | 全景圖標註 |
| linkedTo | Scene → Scene | | iStaging 熱點 |

### 資料屬性
| 屬性 | Domain → 型別 |
|---|---|
| scientificName（正名） | Taxon → xsd:string |
| rdfs:label@zh-TW／skos:altLabel | Taxon → 字串（中文名、別名） |
| synonym | Taxon → xsd:string |
| taicolId／wikidataQID／inatId／gbifId | Taxon → xsd:string |
| dbhCm、heightM | PlantIndividual → xsd:decimal |
| twd97X、twd97Y | PlantIndividual → xsd:decimal |
| individualCount | （Species, District）彙總 → xsd:integer |
| description | Species → xsd:string（百科、平臺推薦說明） |
| inatObservationCount | Species → xsd:integer |

## 4. 規則、限制與推理（評分 2.3；用 owlrl 推理器真的跑）
1. **遞移**：`parentTaxon`、`partOf` 是 owl:TransitiveProperty。
   新事實例：榕樹 parentTaxon 榕屬 parentTaxon 桑科 ⇒ **榕樹屬於桑科**；台科大 partOf 大安區 partOf 臺北市 ⇒ **台科大在臺北市**。
2. **屬性鏈**：`ofSpecies⁻ ∘ locatedIn ∘ partOf ⊑ occursIn`。
   新事實例：清冊有一株榕樹在大安區新生南路 ⇒ **榕樹 occursIn 大安區、occursIn 臺北市**。
3. **反向**：`locatedIn` ↔ `hasIndividual`。
4. **子類別推理**：Endemic ⊑ Native ⇒ 臺灣欒樹（特有）自動被查「原生」時找到。
5. **互斥**：Native、Naturalized、Cultivated 兩兩互斥；Evergreen、Deciduous 互斥。兩個來源給出互斥的值時推理器回報矛盾 ⇒ 產生 **SourceConflict**（知識發現 D1）。
6. **基數**：PlantIndividual 恰好一個 `ofSpecies`；Species 恰好一個正名；`hasLeafHabit` 至多一個。違反者列為資料問題。
7. **自訂規則（Python／SPARQL CONSTRUCT）**：官方頁學名 ≠ TaiCOL 正名 ⇒ OutdatedName；同一 taicol_id 在不同來源有不同中文名 ⇒ NameInconsistency。

Demo 講 1、2、5；其餘放投影片。

## 5. 重用與對齊（評分 2.4）
| 我們的 | 重用／對齊 | 關係 |
|---|---|---|
| Taxon、scientificName | Darwin Core `dwc:Taxon`、`dwc:scientificName`；Wikidata P225 | 等同 |
| PlantIndividual、Occurrence 概念 | Darwin-SW `dsw:IndividualOrganism`、`dwc:Occurrence` | 子類別 |
| parentTaxon | Wikidata P171 | 等同 |
| hasUse | Wikidata P366 | 等同 |
| Place、partOf | schema.org `Place`、`containedInPlace` | 等同 |
| InformationSource、assertedBy | PROV-O `prov:Entity`、`prov:wasDerivedFrom` | 重用 |
| 中文名、別名 | SKOS `prefLabel`／`altLabel` | 重用 |
| 性狀類別 | Planteome Plant Trait Ontology／Plant Ontology 的對應術語 | `skos:closeMatch`（建置時逐一查證 ID） |
| 每個物種 | Wikidata QID、TaiCOL ID | `owl:sameAs`／識別碼 |

**新增的**（標準裡沒有）：StreetTree／CampusTree、Scene 與 iStaging 熱點、occursIn 屬性鏈、DataIssue 類別階層、原生性互斥公理。

## 6. Ontology 圖與欄位對應（評分 2.5）
| 原始欄位 | 來源 | 對應到 |
|---|---|---|
| TreeType | 清冊（臺北市） | 先正規化（臺↔台）→ TaiCOL → Species；每列一個 StreetTree `ofSpecies` |
| Dist、Region | 清冊（臺北市） | District、Road 實例；`locatedIn`、`partOf` |
| Diameter、TreeHeight、TWD97X/Y | 清冊（臺北市） | dbhCm、heightM、座標 |
| town_na、road_na、site | 清冊（新北市） | 同上 |
| common_name、scientific_name | 平臺 | Species 標籤；學名經 TaiCOL 正規化 |
| growth_name、flower_phase、fruit_phase | 平臺 | hasGrowthForm、floweringIn、fruitingIn |
| announcement | 平臺 | description；LLM 抽取來源 |
| taxon_id、simple_name、synonyms、higher_taxa、alien_type、is_endemic、redlist | TaiCOL | 主鍵、正名、synonym、parentTaxon、OriginStatus、ConservationStatus |
| QID、P366、P3151 | Wikidata | sameAs、hasUse、inatId |
| 開花月份直方圖、觀察數 | iNaturalist | floweringIn、inatObservationCount |
| 條目全文 | 維基 | description；LLM 抽取性狀 → hasTrait |
| 頁面標題、學名、別名、特徵、種植地點、區域分類 | 校園 | CampusTree、CampusZone、OfficialPage |
| 全景圖、植物、位置 | 全景圖標註 | Scene、`depictedIn` |

## 7. 實體消歧與合併（評分 3.2）
主鍵：**TaiCOL taxon_id**。流程：字元正規化（臺↔台、ᵡ→×、去命名者與 cv.）→ 學名查 TaiCOL → 查不到用中文名 → 多筆取 accepted＋種級 → 栽培品種另立 Cultivar。所有寫法存 altLabel／synonym，每次合併記一筆紀錄給網頁顯示。

台科大 23 種已遇到的例子：

| 原始寫法 | 問題 | 結果 |
|---|---|---|
| 麵包樹 *Artocarpus incisa* | 舊學名，學名查不到，改用中文名 | *Artocarpus altilis* |
| 檸檬桉 *Eucalyptus citriodora*（組員資料寫 *Corymbia citriodora*） | 三種寫法 | *E. maculata* var. *citriodora* |
| 印度紫檀 *Pterocarpus indicus* | TaiCOL 用 *indica* | 同一節點 |
| 豔紫荊 *Bauhinia ᵡ blakeana* | 上標字元當雜交符號 | 正規化成 × |
| 染井吉野櫻 *Prunus ᵡ yedoensis*（組員寫 *Cerasus × yedoensis*） | 屬的處理不同 | *Prunus yedoensis* |
| 墨染櫻 | 栽培品種 | 不併入大島櫻，另立 Cultivar |
| 臺灣欒樹／台灣欒樹（組員寫 *Koelreuteria elegans* subsp. *formosana*） | 用字與學名處理不同 | 同一節點 |

擴大到數百種後，清冊的俗名（如「臺灣欒樹」「台灣欒樹」）會產生更多案例，數字由程式統計。

## 8. 已知限制（評分 1.3）
- 清冊只有臺北市、新北市完整；其他縣市資料殘缺（台中只 1 筆）。
- iNaturalist 開花紀錄稀少，花期以林保署平臺為主、iNat 為輔；裸子植物（落羽松、南洋杉）本來就沒有花。
- 中文維基條目長短不一，LLM 抽出的性狀有錯誤率，抽樣人工檢查並在網頁標示。
- Wikidata 用途標籤混有簡體字，建圖前轉繁體。
- 台科大解說網站的「種植地點」是物種層級的描述，全景圖才是實際觀察。
