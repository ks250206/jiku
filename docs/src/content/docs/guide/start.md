---
title: 導入とはじめの一歩
description: Jiku（軸）をプロジェクトへ追加し、ラベル付き多次元配列の作成からスペクトル解析までを実行する手順。
---

Jiku（軸）は、Shiki の標準ライブラリ（`std.numpy`、`std.units`、`std.fft`、`std.netcdf`、`std.zarr` など）を土台に、**軸名・座標・単位・欠損マスク**を備えた多次元配列を提供するライブラリです。外部クレートへの依存はなく、Shiki 0.15.2 以降の環境で動作します。

## プロジェクトへの追加

手元の `jiku` リポジトリを依存に追加する場合は、`shiki add` コマンドを使うか、`shiki.toml` の `[dependencies]` に直接記述します。

```bash
shiki add jiku --path ../jiku
```

`shiki.toml` には次のように記述されます（リポジトリ内の `examples/spectrum/shiki.toml` と同じ構成です）。

```toml
[package]
name = "spectrum"
version = "0.1.0"
edition = "2026"

[dependencies]
jiku = { path = "../jiku" }
```

`jiku` リポジトリ自身のテストを実行して環境を確認するには、リポジトリ直下で次を実行します。

```bash
shiki test
```

## 軸（Axis）と配列（DataArray）を作る

Jiku では最初に軸（`Axis`）を定義し、その軸の配列とフラットな行優先の `F64` 値配列を組み合わせて `DataArray` を作ります。軸には用途に応じた 4 種類のコンストラクタがあります。

| 関数 | 用途 | 単位 | 座標ラベルの型 |
|---|---|---|---|
| `j.numbers(name, xs, unit)` | 周波数・温度・時間などの物理数値軸 | 任意（例 `"Hz"`, `"s"`） | `Label.Num(F64)` |
| `j.strings(name, xs)` | チャネル名・試料名などのカテゴリ軸 | `""` | `Label.Text(String)` |
| `j.positions(name, n)` | 物理座標がなく位置番号だけが分かる軸（`0 ..< n`） | `""` | `Label.Num(F64)`（`positional = true`） |
| `j.timestamps(name, iso)` | ISO 8601 文字列から作る UTC Unix ミリ秒軸 | `"ms since 1970-01-01 00:00:00"` | `Label.Num(F64)` |

### 2 次元測定データの作成例

2 つのチャネル（`"A"`, `"B"`）と 3 つの時刻点（`0.0`, `1.0`, `2.0` s）を持つ 2 次元配列を作る例です。値は **行優先（C 順）** のフラットな `Array[F64]` で渡します。

```shiki
import jiku as j

fn build_measurement() -> Result[j.DataArray, String] {
  let channel = j.strings("channel", ["A", "B"])?
  let time = j.numbers("time", [0.0, 1.0, 2.0], "s")?

  // 欠損のない配列は j.array
  let full = j.array([channel, time], [1.0, 2.0, 3.0, 4.0, 5.0, 8.0], "V")?

  // 欠損を含む配列は j.masked（valid は値配列と同じ長さ・同じ順序）
  let with_gap = j.masked(
    [channel, time],
    [1.0, 2.0, 3.0, 4.0, 0.0, 8.0],
    [true, true, true, true, false, true],
    "V",
  )?

  Ok(with_gap)
}
```

値を取り出すときは `j.values(a)` で行優先の `Array[F64]` を取得できます。形状や軸情報は `a.data.shape`・`a.axes`・`a.valid`・`a.unit` から参照します。

## 最初のスペクトル解析サンプル

等間隔な時間軸を持つ 1 次元波形から、`j.spectrum` で実 FFT の未正規化振幅スペクトルを求める完全なサンプルです（`examples/spectrum/src/main.shiki` 準拠）。

```shiki
import jiku as j

fn main() -> Result[Unit, String] effects { Console } {
  let t = j.numbers("t", [0.0, 0.25, 0.5, 0.75], "s")?
  let x = j.array([t], [1.0, -1.0, 1.0, -1.0], "V")?

  // 周波数軸名 "f" を指定して実 FFT の振幅スペクトルを計算
  let spec = j.spectrum(x, "f")?

  // 周波数座標は [0.0, 1.0, 2.0] Hz、ナイキスト周波数 2.0 Hz の振幅は 4.0 V
  assert spec.axes[0].unit == "Hz"
  assert spec.axes[0].labels == [j.Num(0.0), j.Num(1.0), j.Num(2.0)]
  assert j.values(spec)[2] == 4.0
  println(j.values(spec))
  Ok(())
}
```

`j.spectrum` は時間軸の単位（`"s"` や `"ms"`、`"ms since ..."` など）を `std.units` で秒へ換算してから周波数軸（単位 `"Hz"`）を生成します。

## データの不変条件と上限

Jiku は配列の構築時と変形時に次の不変条件を必ず検査し、違反があれば `Err(String)` を返します。

- **軸名と座標の一意性**：軸名は空文字列にできず、1 つの配列内で重複できません。各軸内の座標ラベルも重複できません。
- **数値座標の厳密一致**：数値軸の座標は有限値（`is_finite()`）のみ許可されます（`NaN` や `INFINITY` はエラー）。`0.0` と `-0.0` は同一点とみなされます。浮動小数点数の自動的な近似一致は行いません。
- **欠損マスクと `NaN` の分離**：`masked` の `valid` 配列が `false` の位置は「欠損」として扱われ、格納されている数値は未定義です。逆に `valid` が `true` であれば、値が `F64.NAN` でも「測定値としての `NaN`」として演算・集計に伝播します。
- **次元数と要素数の上限**：1 つの `DataArray`（および `Labeled[T]`）は **最大 16 次元**、**最大 1,048,576 要素** です。大規模データを扱う場合は、チャンク単位で遅延読み込みする [`Chunks`](../operations/#遅延チャンク処理-chunks) を使用します。

## 次のステップ

- 座標や位置によるデータ抽出・範囲切り出し・補間・軸の変形は [選択・範囲切り出し・軸操作](../selection/) へ進んでください。
- 座標整列・SI 単位計算・集計・時系列処理・NetCDF / Zarr 入出力は [座標整列・演算・解析と入出力](../operations/) を参照してください。
