---
title: API リファレンス
description: Jiku（軸）のすべての公開型・列挙型・構造体・関数の完全なリファレンス。
---

`src/lib.shiki` で公開されているすべての型と関数の一覧です。利用側では `import jiku as j` のようにインポートして呼び出します。

## 公開型

### `Label`

座標 1 点のラベルを表す列挙型です。

```shiki
pub enum Label {
  Num(F64),
  Text(String),
}
```

- `Num(F64)`：数値座標。構築時に有限値（`is_finite()`）であることが検査され、`0.0` と `-0.0` は同一点として扱われます。
- `Text(String)`：文字列座標。

### `Join`

2 つの配列やデータセット間で共通軸の座標を整列するときの結合モードです。

```shiki
pub enum Join {
  Exact,
  Inner,
  Outer,
}
```

- `Exact`：共通軸の座標列が完全一致している場合のみ成功します。
- `Inner`：共通する座標だけを左側の座標順で抽出します。
- `Outer`：左側の座標をすべて保ち、右側だけに存在する座標を末尾へ順に追加します（片側にない位置は欠損）。

### `Stat`

集計関数（`aggregate`, `rolling`, `groupby`, `resample`）に渡す統計量です。

```shiki
pub enum Stat {
  Sum,
  Average,
  Minimum,
  Maximum,
  Variance,
  StdDev,
  Median,
  Count,
}
```

- `Variance` と `StdDev` は母集団基準（`m2 / n`）です。
- `Count` のみ有効値 0 件のときに `0.0`（有効、単位 `""`）を返します。その他は有効値 0 件で欠損になります。
- 有効値の中に `NaN` が含まれる場合、`Count` 以外は `Some(NaN)` を返します。

### `Axis`

名前・座標列・単位を持つ 1 次元の軸です。

```shiki
pub struct Axis {
  pub name: String,
  pub labels: Array[Label],
  pub unit: String,
  pub positional: Bool,
}
```

- `name`：空でない軸名。
- `labels`：重複のない座標ラベル列（最大 1,048,576 要素）。
- `unit`：物理単位文字列（文字列軸・位置軸では `""`）。
- `positional`：`positions` で作成された位置軸なら `true`、物理座標軸なら `false`。

### `DataArray`

ラベル付き軸・行優先の `std.numpy.NDArray`・有効性マスク・値の単位を束ねる構造体です。

```shiki
pub struct DataArray {
  pub axes: Array[Axis],
  pub data: np.NDArray,
  pub valid: Array[Bool],
  pub unit: String,
}
```

- 最大 16 次元、総要素数最大 1,048,576。
- `valid[i] == false` の位置は欠損であり、対応する `data` の格納値は未定義です。

### `Labeled[T]`

任意の要素型 `T` と文字列属性マップを保持する汎用ラベル付き配列です。

```shiki
pub struct Labeled[T] {
  pub axes: Array[Axis],
  pub values: Array[T],
  pub valid: Array[Bool],
  pub unit: String,
  pub attributes: Map[String, String],
}
```

### `Chunks`

チャンク単位で遅延読み込み・変換・畳み込みを行うストリーム表現です。

```shiki
pub struct Chunks {
  pub count: Int,
}
```

---

## 軸の構築

| シグネチャ | 説明 |
|---|---|
| `numbers(name: String, xs: Array[F64], unit: String) -> Result[Axis, String]` | 有限な `F64` 座標と単位から数値軸を作る。空名・非有限値・重複座標・1,048,576 超過はエラー |
| `strings(name: String, xs: Array[String]) -> Result[Axis, String]` | 文字列座標からカテゴリ軸を作る（単位 `""`）。空名・重複座標・上限超過はエラー |
| `positions(name: String, n: Int) -> Result[Axis, String]` | `0.0 ..< n` の位置軸（`positional = true`、単位 `""`）を作る。`n < 0` または `n > 1048576` はエラー |
| `timestamps(name: String, iso: Array[String]) -> Result[Axis, String]` | ISO 8601 文字列を `std.time.parse` で Unix ミリ秒に変換し、単位 `"ms since 1970-01-01 00:00:00"` の数値軸を作る。`F64` 整数精度（`±9007199254740991` ms）を超える時刻や重複時刻はエラー |

---

## `DataArray` の構築と値取得

| シグネチャ | 説明 |
|---|---|
| `array(axes: Array[Axis], xs: Array[F64], unit: String) -> Result[DataArray, String]` | 全要素を有効（`valid = true`）として `DataArray` を作る。16 次元超過・軸名重複・要素数不一致・1,048,576 超過はエラー |
| `masked(axes: Array[Axis], xs: Array[F64], valid: Array[Bool], unit: String) -> Result[DataArray, String]` | 有効性マスク `valid` 付きで `DataArray` を作る。`xs` と `valid` の長さは軸長積と一致する必要がある |
| `values(a: DataArray) -> Array[F64]` | `a.data` の要素を行優先の `Array[F64]` として返す |

---

## 選択・範囲切り出し

| シグネチャ | 説明 |
|---|---|
| `isel(a: DataArray, name: String, j: Int) -> Result[DataArray, String]` | 軸 `name` の位置 `j`（0 始まり）を選択し、その軸を落とす。`isel_with(a, name, j, false)` と等価 |
| `isel_with(a: DataArray, name: String, j: Int, keep_dim: Bool) -> Result[DataArray, String]` | 位置 `j` で選択する。`keep_dim == true` のときは長さ 1 の軸を残す。範囲外や未知の軸名はエラー |
| `sel(a: DataArray, name: String, label: Label) -> Result[DataArray, String]` | 軸 `name` から完全一致する座標 `label` を選択し、その軸を落とす。`sel_with(a, name, label, false)` と等価 |
| `sel_with(a: DataArray, name: String, label: Label, keep_dim: Bool) -> Result[DataArray, String]` | 座標 `label` で選択する。`keep_dim == true` のときは長さ 1 の軸を残す。座標型違い・未存在はエラー |
| `select(a: DataArray, name: String, labels: Array[Label]) -> Result[DataArray, String]` | 指定したラベル配列の順序で複数点を抽出する。位置軸の場合は抽出後に `0 ..< labels.len()` へ振り直す |
| `take(a: DataArray, name: String, indices: Array[Int]) -> Result[DataArray, String]` | 0 始まりの位置配列の順序で複数点を抽出する。範囲外・重複位置はエラー。位置軸は 0 始まりに振り直す |
| `slice(a: DataArray, name: String, low: F64, high: F64) -> Result[DataArray, String]` | 数値軸の `low <= v <= high`（両端含む）を満たす要素を元の軸順のまま抽出する。非数値軸・非有限値・`high < low` はエラー |
| `nearest(a: DataArray, name: String, target: F64) -> Result[DataArray, String]` | 空でない数値軸で `target`（有限値）に最も近い 1 点を `isel` で抽出する。同距離なら先頭を採用 |

---

## 軸の並べ替え・変形

| シグネチャ | 説明 |
|---|---|
| `transpose(a: DataArray, names: Array[String]) -> Result[DataArray, String]` | 全軸を指定した軸名配列の順に並べ替える。次元数不一致・未知軸・重複軸はエラー |
| `reindex(a: DataArray, axis: Axis) -> Result[DataArray, String]` | 同名・同単位・同座標型の `axis` に座標を再配置する。元にない座標は欠損（値 `0.0`, `valid = false`）になる |
| `rename(a: DataArray, name: String, new_name: String) -> Result[DataArray, String]` | 軸 `name` の名前を `new_name` に変更する。空名・既存軸との重複はエラー |
| `swap_dims(a: DataArray, x: String, y: String) -> Result[DataArray, String]` | 2 つの軸 `x` と `y` の位置を入れ替える |
| `squeeze(a: DataArray) -> Result[DataArray, String]` | 長さ `1` の軸をすべて取り除く |
| `expand_dims(a: DataArray, axis: Axis) -> Result[DataArray, String]` | 指定した軸 `axis` を先頭（0 番目）に追加し、その長さぶん値を複製する |

---

## 配列の結合・分割・データセット

| シグネチャ | 説明 |
|---|---|
| `concat(parts: Array[DataArray], name: String) -> Result[DataArray, String]` | 既存軸 `name` に沿って複数配列を連結する。他の軸と値単位は `Exact` 一致が必要。物理軸の座標重複はエラー、位置軸は連番に振り直す |
| `stack(parts: Array[DataArray], axis: Axis) -> Result[DataArray, String]` | 同じ軸・座標・値単位を持つ配列群を、新しい先頭軸 `axis`（`axis.labels.len() == parts.len()`）で積み上げる |
| `unstack(a: DataArray, name: String) -> Result[Array[DataArray], String]` | 軸 `name` の各位置で `isel` した `DataArray` の配列を返す |
| `dataset(vars: Array[(String, DataArray)]) -> Result[Map[String, DataArray], String]` | 名前付き変数のマップを作る。空名・重複名を拒否し、共有する同名軸の座標と単位が `Exact` に一致することを検査する |
| `merge(vars: Array[(String, DataArray)], mode: Join) -> Result[Map[String, DataArray], String]` | 共有する同名軸だけを `mode` で整列して `dataset` を作る。非共有軸はブロードキャストしない |
| `combine_first(a: DataArray, b: DataArray) -> Result[DataArray, String]` | 値単位が一致する 2 配列を `Join.Outer` で整列し、左の有効値を優先、左が欠損なら右の有効値で補う |

---

## 座標整列・演算・単位変換

| シグネチャ | 説明 |
|---|---|
| `align(a: DataArray, b: DataArray) -> Result[(DataArray, DataArray), String]` | `align_with(a, b, Join.Exact)` と等価 |
| `align_with(a: DataArray, b: DataArray, mode: Join) -> Result[(DataArray, DataArray), String]` | `mode` に従って共通軸を整列し、非共有軸をブロードキャストした `(DataArray, DataArray)` ペアを返す |
| `add(a: DataArray, b: DataArray) -> Result[DataArray, String]` | `add_with(a, b, Join.Exact)` と等価 |
| `add_with(a: DataArray, b: DataArray, mode: Join) -> Result[DataArray, String]` | `mode` で整列して要素ごとに加算する。値単位の一致が必要 |
| `subtract(a: DataArray, b: DataArray) -> Result[DataArray, String]` | `subtract_with(a, b, Join.Exact)` と等価 |
| `subtract_with(a: DataArray, b: DataArray, mode: Join) -> Result[DataArray, String]` | `mode` で整列して要素ごとに減算（`a - b`）する。値単位の一致が必要 |
| `mul(a: DataArray, b: DataArray) -> Result[DataArray, String]` | `Join.Exact` で整列して乗算し、SI 単位を合成する（オフセット／基準時刻単位はエラー） |
| `div(a: DataArray, b: DataArray) -> Result[DataArray, String]` | `Join.Exact` で整列して除算（`a / b`）し、SI 単位の指数を減算する |
| `pow(a: DataArray, k: Int) -> Result[DataArray, String]` | 各有効要素を `k` 乗し、単位も `k` 乗する（`-16 <= k <= 16`、`k == 0` なら無次元 `""`） |
| `scale(a: DataArray, k: F64) -> Result[DataArray, String]` | 各有効要素に定数 `k` を掛ける（単位維持） |
| `offset(a: DataArray, k: F64) -> Result[DataArray, String]` | 各有効要素に定数 `k` を足す（単位維持） |
| `clip(a: DataArray, low: F64, high: F64) -> Result[DataArray, String]` | 各有効要素を `[low, high]` に収める。`low > high` または `NaN` はエラー |
| `map(a: DataArray, f: fn(F64) -> F64) -> Result[DataArray, String]` | 各有効要素に `f` を適用する（欠損はそのまま、単位維持） |
| `zip_with(a: DataArray, b: DataArray, mode: Join, unit: String, f: fn(F64, F64) -> F64) -> Result[DataArray, String]` | `mode` で整列し、双方有効な要素に `f(x, y)` を適用して指定した `unit` で返す |
| `convert(a: DataArray, unit: String) -> Result[DataArray, String]` | `std.units.convert` で値を `a.unit` から `unit` へ換算する |

---

## 欠損処理・補間

| シグネチャ | 説明 |
|---|---|
| `isnull(a: DataArray) -> Array[Bool]` | 欠損位置が `true` となる真偽値配列（`!a.valid[i]`）を返す |
| `mask(a: DataArray, hide: Array[Bool]) -> Result[DataArray, String]` | `hide[i] == true` の位置を欠損にする（`valid[i] = valid[i] && !hide[i]`）。長さ不一致はエラー |
| `where_true(a: DataArray, keep: fn(F64) -> Bool) -> Result[DataArray, String]` | `keep(x)` が `false` の位置を欠損にする（既存の欠損も維持） |
| `fillna(a: DataArray, value: F64) -> Result[DataArray, String]` | 欠損位置を `value` で埋め、全要素を有効にする |
| `dropna(a: DataArray, name: String, all_missing: Bool) -> Result[DataArray, String]` | 軸 `name` に沿って欠損スライスを除去する。`all_missing == true` なら全欠損の位置のみ、`false` なら欠損を 1 つでも含む位置を除去 |
| `interp(a: DataArray, name: String, labels: Array[F64]) -> Result[DataArray, String]` | 狭義単調増加の物理数値軸 `name` で新座標 `labels` へ線形補間する。範囲外や両端のどちらかが欠損の内挿点は欠損 |
| `interpolate_na(a: DataArray, name: String) -> Result[DataArray, String]` | 狭義単調増加の物理数値軸 `name`（2 点以上）に沿って、左右を有効値で挟まれた欠損だけを線形補間する |

---

## 集計・移動窓・グループ化・リサンプリング

| シグネチャ | 説明 |
|---|---|
| `reduce(a: DataArray, name: String, unit: String, f: fn(Array[F64]) -> Option[F64]) -> Result[DataArray, String]` | 軸 `name` に沿った各スライスの有効値配列を `f` に渡し、`Some(v)` なら有効、`None` なら欠損として軸を縮約する |
| `aggregate(a: DataArray, name: String, op: Stat) -> Result[DataArray, String]` | 軸 `name` に沿って統計量 `op` を集計する |
| `sum(a: DataArray, name: String) -> Result[DataArray, String]` | `aggregate(a, name, Stat.Sum)` のショートカット |
| `mean(a: DataArray, name: String) -> Result[DataArray, String]` | `aggregate(a, name, Stat.Average)` のショートカット |
| `min(a: DataArray, name: String) -> Result[DataArray, String]` | `aggregate(a, name, Stat.Minimum)` のショートカット |
| `max(a: DataArray, name: String) -> Result[DataArray, String]` | `aggregate(a, name, Stat.Maximum)` のショートカット |
| `variance(a: DataArray, name: String) -> Result[DataArray, String]` | `aggregate(a, name, Stat.Variance)` のショートカット（母分散、単位は 2 乗） |
| `stddev(a: DataArray, name: String) -> Result[DataArray, String]` | `aggregate(a, name, Stat.StdDev)` のショートカット（母標準偏差） |
| `median(a: DataArray, name: String) -> Result[DataArray, String]` | `aggregate(a, name, Stat.Median)` のショートカット |
| `rolling(a: DataArray, name: String, width: Int, min_valid: Int, op: Stat) -> Result[DataArray, String]` | 軸 `name` の各位置を末尾とする幅 `width` の移動窓で集計する。有効数が `min_valid` 未満なら欠損。`width < 1`、`min_valid < 1`、`min_valid > width` はエラー |
| `groupby(a: DataArray, name: String, groups: Array[String], op: Stat) -> Result[DataArray, String]` | 座標ごとのグループラベル `groups` でまとめて集計し、初出順の文字列軸で返す |
| `resample(a: DataArray, name: String, width: F64, origin: F64, op: Stat) -> Result[DataArray, String]` | 物理数値軸（1 点以上・狭義単調増加）を `origin` 基準・幅 `width`（正の有限値）の左閉右開区間に分けて集計し、データがある区間のみ昇順で返す |

---

## 科学計算・線形代数

| シグネチャ | 説明 |
|---|---|
| `integrate(a: DataArray, name: String) -> Result[DataArray, String]` | 狭義単調増加の物理数値軸（2 点以上）に沿って台形則で積分する。軸内に欠損があるスライスは欠損。単位は値単位 × 区間単位 |
| `differentiate(a: DataArray, name: String) -> Result[DataArray, String]` | 狭義単調増加の物理数値軸（2 点以上）に沿って数値微分する（内部 3 点差分、両端片側差分）。参照点に欠損があれば欠損。単位は値単位 / 区間単位 |
| `spectrum(a: DataArray, frequency_name: String) -> Result[DataArray, String]` | 欠損のない 1 次元配列かつ等間隔な時間次元軸に対して実 FFT を実行し、周波数軸 `frequency_name`（単位 `"Hz"`）と未正規化振幅（入力単位維持）を返す |
| `dot(a: DataArray, b: DataArray, name: String) -> Result[DataArray, String]` | 両配列が持つ軸 `name` について `sum(mul(a, b)?, name)` を計算する |
| `matmul(a: DataArray, b: DataArray) -> Result[DataArray, String]` | 欠損のない 2 次元配列どうしの行列積。`a.axes[1]` と `b.axes[0]` の軸名・座標・単位が `Exact` 一致する必要があり、出力単位は両者の積 |

---

## ファイル形式（NetCDF / Zarr）

| シグネチャ | 説明 |
|---|---|
| `from_netcdf(ds: nc.Dataset, name: String) -> Result[DataArray, String]` | `std.netcdf.Dataset` から数値変数 `name` を読み込む。同名座標変数がなければ位置軸、`_FillValue` / `missing_value` 一致点は欠損 |
| `to_netcdf(a: DataArray, name: String, fill: F64) -> Result[nc.Dataset, String]` | 数値軸・位置軸の `DataArray` を 1 変数の `nc.Dataset` に変換する。`fill` は実測値と衝突しない有限値が必要 |
| `to_zarr(a: DataArray, chunks: Array[Int]) -> Result[z.ZArray, String]` | Zarr v3 の `ZArray`（`float64`, `NoCodec`）へ変換する。`jiku.axis.*` と Base64 ビットパックの `jiku.valid` を使用し、メタデータが 64 KiB を超える場合はエラー |
| `from_zarr(a: z.ZArray) -> Result[DataArray, String]` | `ZArray` から `DataArray` を復元する。`jiku.axis.*` がない軸は位置軸、`jiku.valid` は 0.2 ビットパック形式・0.1 真偽値配列形式の両方に対応 |

---

## 型付き配列 `Labeled[T]`

| シグネチャ | 説明 |
|---|---|
| `labeled[T](axes: Array[Axis], xs: Array[T], valid: Array[Bool], unit: String, attributes: Map[String, String]) -> Result[Labeled[T], String]` | 任意の要素型 `T` と属性マップを持つ `Labeled[T]` を構築する |
| `at[T](a: Labeled[T], coords: Array[(String, Label)]) -> Result[Option[T], String]` | 全軸分の `(軸名, Label)` を指定して単一要素を取得する（欠損位置は `None`） |
| `map_values[T, U](a: Labeled[T], f: fn(T) -> U, unit: String) -> Result[Labeled[U], String]` | 全要素（欠損位置の格納値を含む）に `f` を適用し、新しい単位 `unit` で返す（属性維持） |
| `map_valid[T, U](a: Labeled[T], f: fn(T) -> U, fill: U, unit: String) -> Result[Labeled[U], String]` | 有効要素にのみ `f` を適用し、欠損位置には `fill` を入れる（マスク・属性維持） |
| `numeric[T](a: Labeled[T], f: fn(T) -> F64, unit: String) -> Result[DataArray, String]` | 有効要素を `f` で `F64` へ変換し（欠損位置は `0.0`）、`DataArray` を作る |

---

## 遅延チャンク処理 `Chunks`

| シグネチャ | 説明 |
|---|---|
| `chunks(count: Int, load: fn(Int) -> Result[DataArray, String]) -> Result[Chunks, String]` | チャンク数 `count`（0 以上）と遅延ローダー関数から `Chunks` を作る |
| `chunk(c: Chunks, index: Int) -> Result[DataArray, String]` | `0 <= index < c.count` のチャンクを読み込む。失敗時は `"chunk <index>: ..."` 形式でエラーを返す |
| `map_chunks(c: Chunks, f: fn(DataArray) -> Result[DataArray, String]) -> Chunks` | 各チャンクに適用する変換関数 `f` を遅延合成した新しい `Chunks` を返す |
| `fold_chunks[T](c: Chunks, initial: T, f: fn(T, DataArray) -> Result[T, String]) -> Result[T, String]` | `0 ..< c.count` のチャンクを順に読み込みながら `f` で畳み込み集計する |
