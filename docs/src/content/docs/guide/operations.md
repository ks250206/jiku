---
title: 座標整列・演算・解析と入出力
description: Join モードによる座標整列、SI 単位を保つ算術・微積分・FFT、集計・時系列処理、NetCDF/Zarr 往復、型付き配列と遅延チャンク。
---

Jiku の演算はすべて**軸名と座標を基準**に実行されます。軸の順番や片側にだけ存在する軸の違いを自動で調整しつつ、座標の不一致や単位の混在は明示的なエラーとして防ぎます。

## 座標整列とブロードキャスト（`align` / `Join`）

2 つの `DataArray` を比較・演算するときは、軸名ごとに座標を揃えます。結合規則は `Join` 列挙型で指定します。

| `Join` 値 | 共通軸の座標の扱い |
|---|---|
| `Join.Exact`（既定） | 共通軸の座標ラベル列が**完全一致**していないとエラー |
| `Join.Inner` | 共通する座標だけを**左側の配列の座標順**で残す（共通部分が空でも長さ 0 軸として返す） |
| `Join.Outer` | 左側の座標をすべて並べ、末尾に右側だけの座標を順に追加する（片側にない位置は欠損） |

共通軸の座標型（数値・文字列・位置）や軸の単位が異なる場合は、どの `Join` モードでもエラーになります。

### ブロードキャストと軸順の規則

- 出力の軸順は **「左の配列の軸順 ＋ 右の配列にだけ存在する軸（登場順）」** になります。
- **片側に存在しない軸だけ**を自動的に拡張（ブロードキャスト）します。軸の順番が入れ替わっている 2 次元配列どうし（例：`["sample", "f"]` と `["f", "sample"]`）も、軸名で対応付けて計算できます。
- **同名の軸で長さが 1 の座標を別の座標へ自動複製することはしません**（暗黙の座標すり替えを防ぐため）。

```shiki
import jiku as j

@test fn alignment_and_broadcast() {
  let f1 = j.numbers("f", [100.0, 10.0], "Hz").unwrap()
  let f2 = j.numbers("f", [10.0, 1.0], "Hz").unwrap()
  let a = j.array([f1], [2.0, 4.0], "V").unwrap()
  let b = j.array([f2], [3.0, 5.0], "V").unwrap()

  // Inner: 共通座標 [10.0] のみで加算
  let inner = j.add_with(a, b, j.Inner).unwrap()
  assert inner.axes[0].labels == [j.Num(10.0)]
  assert j.values(inner) == [7.0]

  // Outer: 座標 [100.0, 10.0, 1.0] に拡張（片側欠損の位置は false）
  let outer = j.add_with(a, b, j.Outer).unwrap()
  assert outer.valid == [false, true, false]
  assert j.values(outer)[1] == 7.0

  // 2 次元配列から 1 次元断面を引く（欠けている軸 "sample" に自動ブロードキャスト）
  let s = j.strings("sample", ["甲", "乙"]).unwrap()
  let y = j.numbers("f", [3.0, 2.0, 1.0], "Hz").unwrap()
  let grid = j.array([s, y], [1.0, 2.0, 3.0, 4.0, 5.0, 6.0], "A").unwrap()
  let ref_row = j.sel(grid, "sample", j.Text("乙")).unwrap()
  assert j.values(j.subtract(grid, ref_row).unwrap()) == [-3.0, -3.0, -3.0, 0.0, 0.0, 0.0]
}
```

演算前に整列済みのペア自体が必要な場合は `j.align(a, b)` または `j.align_with(a, b, mode)` を使います。

## 演算と SI 単位の合成

Jiku は `std.units` を使って値の単位を管理します。

- **加減算（`add`, `add_with`, `subtract`, `subtract_with`）**：両者の `unit` 文字列が一致している必要があります。単位が異なる場合は事前に `j.convert(a, unit)` で換算します。
- **乗除算・べき乗（`mul`, `div`, `pow`）**：単位の倍率と 7 つの SI 基本次元（`kg`, `m`, `s`, `A`, `K`, `mol`, `cd`）の指数を合成し、同じ次元の指数を相殺します（`mul` / `div` の整列モードは `Exact`）。
  - 例：`"V"` と `"A"` の積は `convert` で `"W"` に変換でき、`"s"` と `"s"` の商は無次元 `""` になります。
  - `"degC"` のように**オフセットや基準時刻を持つ単位**は直接乗除・べき乗・微積分できません。先に `j.convert(c, "K")` などで絶対単位へ変換してください。
- **単項変換・汎用二項演算**：`scale(a, k)`・`offset(a, k)`・`clip(a, low, high)`・`map(a, f)` は元の単位を維持し、有効な要素だけに処理を行います。`zip_with(a, b, mode, unit, f)` は任意の `Join` モードと出力単位を指定して要素ごとの関数を適用します。

```shiki
import jiku as j

@test fn unit_arithmetic() {
  let v = j.array([], [2.0], "V").unwrap()
  let i = j.array([], [3.0], "A").unwrap()

  // V * A の合成単位を W へ換算
  let p = j.mul(v, i).unwrap()
  assert j.values(j.convert(p, "W").unwrap()) == [6.0]

  // V -> mV 換算
  assert j.values(j.convert(v, "mV").unwrap()) == [2000.0]

  // オフセット単位（degC）の除算はエラー
  let temp = j.array([], [25.0], "degC").unwrap()
  assert j.div(temp, temp).is_err()
}
```

## 集計・移動窓・グループ化・リサンプリング

指定した軸に沿って有効値だけを集計する操作は `Stat` 列挙型（`Sum`, `Average`, `Minimum`, `Maximum`, `Variance`, `StdDev`, `Median`, `Count`）を共通して利用します。

### 軸に沿った集計（`aggregate` / `reduce`）

`sum`, `mean`, `min`, `max`, `variance`, `stddev`, `median` はそれぞれ `aggregate(a, name, op)` のショートカットです。

- **欠損値の扱い**：有効な要素（`valid == true`）だけを対象にします。有効値が 0 件のスライスは、`Stat.Count` のみ `0.0`（有効）を返し、それ以外の統計量は**欠損**になります。
- **分散と標準偏差**：`Variance` と `StdDev` は**母集団基準**（`m2 / n`）で計算します。`Variance` の単位は元の単位の 2 乗、`Count` の単位は `""` になります。
- **カスタム集計**：`reduce(a, name, unit, f)` に `fn(Array[F64]) -> Option[F64]` を渡すと、有効値の配列から任意の集計値を計算できます（`None` を返すと欠損）。

### 移動窓・グループ集計・時系列リサンプリング

| 関数 | 動作と規則 |
|---|---|
| `rolling(a, name, width, min_valid, op)` | 現在位置を末尾とする長さ `width` の後方窓で集計。窓内の有効数が `min_valid` 未満なら欠損（軸形状は維持） |
| `groupby(a, name, groups, op)` | 座標ごとの文字列グループ配列 `groups` でまとめて集計。出力の軸は**初出順の文字列軸** |
| `timestamps(name, iso)` | ISO 8601 時刻文字列の配列を UTC Unix ミリ秒（単位 `"ms since 1970-01-01 00:00:00"`）の数値軸にする（`F64` 精度保証のため ±2^53−1 ミリ秒以内） |
| `resample(a, name, width, origin, op)` | 物理数値軸（1 点以上・狭義単調増加）を `origin` 基準・幅 `width` の**左閉右開区間 `[start, start + width)`** に分割し、**データが存在する区間だけ**を昇順で返す |

```shiki
import jiku as j

@test fn time_series_ops() {
  let t = j.timestamps("time", [
    "2026-01-01T00:00:00Z",
    "2026-01-01T00:00:30Z",
    "2026-01-01T00:01:00Z",
  ]).unwrap()
  let a = j.array([t], [1.0, 3.0, 5.0], "V").unwrap()

  // 60,000 ms（1 分）幅で平均リサンプリング -> [2.0, 5.0]
  let per_min = j.resample(a, "time", 60000.0, 0.0, j.Average).unwrap()
  assert j.values(per_min) == [2.0, 5.0]

  // 窓幅 2、最小有効数 2 の移動和
  let win = j.rolling(a, "time", 2, 2, j.Sum).unwrap()
  assert win.valid == [false, true, true]
  assert j.values(win)[1] == 4.0
}
```

## 科学計算と線形代数

数値軸上の解析や行列演算も、座標と単位を検査しながら実行できます。

- **`integrate(a, name)`**：狭義単調増加の物理数値軸に沿って**台形則**で積分します。その軸に 1 つでも欠損があるスライスは結果が欠損になります。出力単位は「値単位 × 軸の区間単位」です（時刻座標の `" since ..."` は取り除いて区間単位のみ合成します）。
- **`differentiate(a, name)`**：狭義単調増加の物理数値軸に沿って数値微分します。内部点は不等間隔にも対応した **3 点差分**、両端は **片側差分** を用い、参照する点が 1 つでも欠損ならその位置は欠損になります。出力単位は「値単位 / 軸の区間単位」です。
- **`spectrum(a, frequency_name)`**：欠損のない 1 次元配列で、時間次元（`"s"`, `"ms"`, `"ms since ..."` など）を持つ**等間隔**な物理数値軸に対して実 FFT（`std.fft.rfft`）を行い、未正規化振幅スペクトルを返します。出力軸名は `frequency_name`、軸単位は `"Hz"`、値単位は入力のままです。
- **`dot(a, b, name)`**：指定軸 `name` を共通して持つ 2 配列の積（`mul`）を取り、`name` 軸で合計（`sum`）します。
- **`matmul(a, b)`**：欠損のない 2 次元配列どうしの行列積を計算します。左の第 2 軸（`a.axes[1]`）と右の第 1 軸（`b.axes[0]`）が**同じ軸名・同じ座標・同じ単位（`Exact`）**である必要があります。出力単位は両者の積です。

```shiki
let axis = j.numbers("t", [0.0, 1.0, 3.0], "s").unwrap()
let x = j.array([axis], [0.0, 1.0, 9.0], "s").unwrap()

// 微分: s / s -> 無次元 ""
let d = j.differentiate(x, "t").unwrap()
assert d.unit == "" && j.values(d) == [1.0, 2.0, 4.0]

// 積分: s * s -> "s^2" に変換可能
let area = j.integrate(x, "t").unwrap()
assert j.convert(area, "s^2").is_ok()
```

## データセットの構築と統合（`dataset` / `merge` / `combine_first`）

複数の `DataArray` 変数をまとめて扱うための関数です。

- **`dataset(vars)`**：`Array[(String, DataArray)]` から `Map[String, DataArray]` を作ります。変数名の空文字や重複を防ぎ、変数間で**同名の軸を共有している場合に座標・単位が `Exact` に一致していること**を検査します。
- **`merge(vars, mode)`**：変数間で共有されている同名の軸だけを `mode`（`Exact` / `Inner` / `Outer`）で整列し、`dataset` として返します。各変数が持たない他変数の軸へはブロードキャストしません。
- **`combine_first(a, b)`**：2 つの配列を `Join.Outer` で整列し、**左（`a`）が有効なら左の値、左が欠損で右（`b`）が有効なら右の値**を採用して統合します（値の単位は一致必須）。

```shiki
let ds = j.merge([("x", x), ("y", y)], j.Outer).unwrap()
let merged = j.combine_first(x, y).unwrap()
```

## NetCDF・Zarr との変換

標準ライブラリの `std.netcdf` および `std.zarr` と相互変換できます。

### NetCDF（`to_netcdf` / `from_netcdf`）

- **`to_netcdf(a, name, fill)`**：数値軸・位置軸からなる 1 変数を `nc.Dataset` へ書き出します。
  - `fill` には**有限かつ有効な実測値と衝突しない値**を指定します（`_FillValue` 属性に記録されます）。
  - 文字列軸・空軸・変数名と軸名の衝突・順序を変えた位置軸はエラーになります。
- **`from_netcdf(ds, name)`**：数値変数 `name` を読み込みます。同名の 1 次元数値座標変数があれば `numbers`、なければ `positions` として軸を復元します。`_FillValue` / `missing_value` 属性に一致する要素は欠損（`valid = false`）になります。

### Zarr（`to_zarr` / `from_zarr`）

- **`to_zarr(a, chunks)`**：Zarr v3 の `z.ZArray`（`float64`, `NoCodec`）を生成します。
  - 軸名は `dimension_names`、物理軸の型・単位・座標は独自属性 `jiku.axis.<name>` に記録します。
  - 欠損が 1 つもない場合、`jiku.valid` 属性は省略されます。欠損がある場合は各バイトの下位ビットから 8 要素ずつパックした Base64 文字列（`"bits:..."`）として記録します。
  - メタデータ JSON が **64 KiB（65,536 バイト）を超える場合は書き出し前にエラー**になります。順序を変えた位置軸の書き出しにも対応していません。
- **`from_zarr(zarr)`**：`jiku.axis.*` がない次元は `positions` として読み込みます。`jiku.valid` は 0.2 の `"bits:..."` 形式と 0.1 の真偽値配列形式の両方に対応しています。

```shiki
import jiku as j
import std.netcdf as nc
import std.zarr as z

@test fn io_roundtrip() {
  let f = j.numbers("f", [10.0, 20.0], "Hz").unwrap()
  let a = j.masked([f], [7.0, 0.0], [true, false], "V").unwrap()

  // NetCDF 往復
  let bytes = nc.encode(j.to_netcdf(a, "signal", -999.0).unwrap()).unwrap()
  let from_nc = j.from_netcdf(nc.decode(bytes).unwrap(), "signal").unwrap()
  assert from_nc.valid == a.valid && from_nc.unit == "V"

  // Zarr 往復
  let zarr = j.to_zarr(a, [2]).unwrap()
  let store = z.write(z.store(), "signal", zarr.meta, zarr.values).unwrap()
  let from_z = j.from_zarr(z.read(store, "signal").unwrap()).unwrap()
  assert from_z.valid == a.valid && from_z.axes[0].labels == a.axes[0].labels
}
```

## 型付き配列 `Labeled[T]`

`DataArray` は `F64` 専用ですが、64 ビット整数（`Int`）、真偽値（`Bool`）、複素数（`Complex[F64]`）などを精度劣化なく保持し、文字列属性（`attributes: Map[String, String]`）も付けたい場合は `Labeled[T]` を使います。

- `labeled(axes, xs, valid, unit, attributes)` で構築します。
- `at(a, coords)` で全軸の `(軸名, Label)` を指定して単一要素を `Option[T]`（欠損なら `None`）として取得します。
- `map_values(a, f, unit)` は**欠損位置の格納値にも `f` を適用**します。0 除算など欠損位置の値を触りたくない場合は、`map_valid(a, f, fill, unit)` を使って欠損位置に代替値 `fill` を入れます。
- `numeric(a, f, unit)` で有効要素を `F64` へ明示的に射影すると、`DataArray` の全演算へ進めます。

```shiki
import jiku as j

@test fn typed_labeled() {
  let t = j.positions("time", 2).unwrap()
  let attrs = Map.new().insert("source", "detector")
  let z = j.labeled([t], [Complex(3.0, 4.0), Complex(0.0, 1.0)], [true, true], "V", attrs).unwrap()

  assert j.at(z, [("time", j.Num(0.0))]).unwrap() == Some(Complex(3.0, 4.0))
  let mag = j.numeric(z, fn(v: Complex[F64]) { v.abs() }, "V").unwrap()
  assert j.values(mag) == [5.0, 1.0]
}
```

## 遅延チャンク処理 `Chunks`

1 配列の上限（1,048,576 要素）を超える大規模データや逐次読み込みには `Chunks` を使います。

- `chunks(count, load)` はチャンク数 `count` と読み込みクロージャ `load(i)` を登録するだけで、呼び出すまでデータを読み込みません。
- `map_chunks(c, f)` は各チャンクに適用する変換を遅延合成します。
- `chunk(c, index)` で指定インデックスのチャンクを取得し、`fold_chunks(c, initial, f)` で先頭から順に畳み込み集計します。
- 要素数上限は 1 チャンクごとに適用されます。同じチャンクを再取得すると再計算されるため、チャンク境界をまたぐ移動窓などは呼び出し側で前の状態を引き継いでください。読み込みエラー時には `"chunk <index>: ..."` のように元のチャンク番号が付与されます。

```shiki
let stream = j.chunks(5, fn(i: Int) { j.array([], [i.to_f64()], "") }).unwrap()
let scaled = j.map_chunks(stream, fn(a: j.DataArray) { j.scale(a, 2.0) })
let total = j.fold_chunks(
  scaled,
  0.0,
  fn(acc: F64, a: j.DataArray) -> Result[F64, String] { Ok(acc + j.values(a)[0]) },
).unwrap()
assert total == 20.0
```
