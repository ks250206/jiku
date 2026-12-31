---
title: 選択・範囲切り出し・軸操作
description: 軸名と座標による要素の選択、範囲スライス、最近傍検索、並べ替え、結合、および欠損・境界の扱い。
---

Jiku では、配列の何番目の次元かを数える代わりに**軸名（`String`）と座標ラベル（`Label`）**でデータを切り出します。

## 単一要素の選択（`sel` / `isel`）

特定の 1 座標を切り出すには、座標ラベルで探す `sel` と、0 始まりの位置で指定する `isel` を使います。

```shiki
import jiku as j

@test fn single_selection() {
  let sample = j.strings("sample", ["甲", "乙"]).unwrap()
  let freq = j.numbers("f", [3.0, 2.0, 1.0], "Hz").unwrap()
  let a = j.array([sample, freq], [1.0, 2.0, 3.0, 4.0, 5.0, 6.0], "A").unwrap()

  // ラベル "乙" を選択（sample 軸は落ち、1 次元配列になる）
  let row = j.sel(a, "sample", j.Text("乙")).unwrap()
  assert row.data.shape == [3]
  assert j.values(row) == [4.0, 5.0, 6.0]

  // 位置 0 で選択（sample 軸の先頭）
  let first = j.isel(a, "sample", 0).unwrap()
  assert j.values(first) == [1.0, 2.0, 3.0]

  // keep_dim = true を渡すと長さ 1 の軸を残したまま切り出す
  let kept = j.sel_with(a, "f", j.Num(2.0), true).unwrap()
  assert kept.data.shape == [2, 1]
}
```

- `sel` は座標の**型と値の完全一致**を検査します。数値軸に `j.Text(...)` を渡したり、存在しない座標を指定した場合は `Err` を返します。
- `isel` の位置指定は `0 <= j < len` の範囲外だと `Err` になります。
- 次元数を維持したい場合は `sel_with(a, name, label, true)` または `isel_with(a, name, j, true)` を使用します。

## 複数選択・範囲切り出し・最近傍検索

軸を落とさずに複数点を取り出す操作や、数値軸上の範囲・最近傍検索も用意されています。

| 関数 | 指定方法 | 順序と特徴 |
|---|---|---|
| `select(a, name, labels)` | 座標ラベル配列 `Array[Label]` | 指定した `labels` の順序で抽出。未存在・重複・型違いはエラー |
| `take(a, name, indices)` | 0 始まりの位置配列 `Array[Int]` | 指定した `indices` の順序で抽出。範囲外・重複位置はエラー |
| `slice(a, name, low, high)` | 数値範囲 `[low, high]` | **両端（`low <= v <= high`）を含む**。元の軸の順序を維持 |
| `nearest(a, name, target)` | 目標数値 `F64` | 最も近い 1 点を `isel` で抽出（軸は落ちる）。**同距離なら先頭を採用** |

```shiki
import jiku as j

@test fn multi_selection() {
  let ch = j.strings("channel", ["A", "B"]).unwrap()
  let t = j.numbers("time", [0.0, 1.0, 2.0], "s").unwrap()
  let a = j.masked(
    [ch, t],
    [1.0, 2.0, 3.0, 4.0, 0.0, 8.0],
    [true, true, true, true, false, true],
    "V",
  ).unwrap()

  // 範囲切り出し（1.0 と 2.0 の両端を含む）
  let sub = j.slice(a, "time", 1.0, 2.0).unwrap()
  assert sub.data.shape == [2, 2]

  // 1.8 に最も近い座標 2.0 の断面を取得
  let near = j.nearest(a, "time", 1.8).unwrap()
  assert j.values(near) == [3.0, 8.0]

  // 複数ラベル抽出（軸は残る）
  let only_b = j.select(a, "channel", [j.Text("B")]).unwrap()
  assert only_b.data.shape == [1, 3]
  assert j.values(only_b) == [4.0, 0.0, 8.0]
}
```

### 位置軸（`positions`）を切り出したときの規則

`j.positions` で作った位置軸に対して `select`・`take`・`slice`・`dropna` を実行すると、抽出後の位置軸は **0 始まりの連番（`0.0, 1.0, ...`）に振り直されます**。

```shiki
let a = j.array([j.positions("p", 3).unwrap()], [1.0, 2.0, 3.0], "V").unwrap()
let b = j.take(a, "p", [2, 0]).unwrap()
assert j.values(b) == [3.0, 1.0]
assert b.axes[0].labels == [j.Num(0.0), j.Num(1.0)]
```

物理的な座標を保持したまま部分抽出・並べ替えを行いたい場合は、`positions` ではなく `numbers` を使用してください。

## 座標の再配置（`reindex`）と線形補間（`interp`）

既存の配列を新しい座標軸に載せ替える方法は 2 つあります。

- **`reindex(a, axis)`**：同名・同単位・同座標型の新しい `Axis` に座標を並べ替えます。元の配列に存在しなかった座標は**欠損（`valid = false`、値 `0.0`）**になります。
- **`interp(a, name, labels)`**：**狭義単調増加の物理数値軸**（`numeric = true` かつ `positional = false`）に対して線形補間を行います。
  - 元座標に完全一致する点は、その点が有効ならそのまま採用します。
  - 内挿点は左右の隣接点が**両方とも有効**なときのみ線形補間して有効にし、片側でも欠損なら結果も欠損になります。
  - 元の座標範囲外（外挿）は補間せず欠損にします。

```shiki
import jiku as j

@test fn reindex_and_interp() {
  let f = j.numbers("f", [1.0, 3.0], "Hz").unwrap()
  let ch = j.strings("channel", ["A", "B"]).unwrap()
  let a = j.masked(
    [f, ch],
    [1.0, 2.0, 5.0, 6.0],
    [true, false, true, true],
    "V",
  ).unwrap()

  // 0.0 は範囲外で欠損、2.0 は ch A のみ両端が有効なので 3.0 に補間、ch B は片端欠損のため欠損
  let b = j.interp(a, "f", [0.0, 2.0, 3.0]).unwrap()
  assert b.valid == [false, false, true, false, true, true]
  assert j.values(b)[2] == 3.0
  assert j.values(b)[5] == 6.0
}
```

## 軸の並べ替えと形状変形

データの意味を保ったまま軸順・軸名・次元数を変換する関数群です。

| 関数 | 動作 |
|---|---|
| `transpose(a, names)` | 指定した軸名配列の順に全次元を並べ替える（全軸を過不足なく指定） |
| `swap_dims(a, x, y)` | 2 つの軸 `x` と `y` の位置を入れ替える |
| `rename(a, name, new_name)` | 軸名を変更する（空名や既存軸との重複はエラー） |
| `squeeze(a)` | 長さが `1` の軸をすべて取り除く |
| `expand_dims(a, axis)` | 指定した新しい軸を**先頭（0 番目）**に追加し、その長さぶん値を複製する |

```shiki
let c = j.expand_dims(a, j.positions("run", 1).unwrap()).unwrap()
assert j.squeeze(c).unwrap().data.shape == a.data.shape

let swapped = j.swap_dims(a, "time", "channel").unwrap()
let restored = j.transpose(swapped, ["channel", "time"]).unwrap()
assert j.values(restored) == j.values(a)
```

## 配列の結合と分割（`concat` / `stack` / `unstack`）

複数の `DataArray` を 1 つにまとめたり、1 つの軸に沿って分割したりできます。

- **`concat(parts, name)`**：既存の軸 `name` に沿って連結します。連結軸以外の軸名・座標・単位、および値の単位がすべて `Exact` に一致している必要があります（入力間の軸順が異なっていても自動で転置して揃えます）。
  - 物理軸（`numbers` / `strings`）では、連結後に座標ラベルが重複するとエラーになります。
  - 位置軸（`positions`）では、連結後の合計長に合わせて `0 ..< total` へ振り直されます。
- **`stack(parts, axis)`**：すべての入力配列が同じ軸・座標・単位を持つとき、新しい `axis`（長さは `parts.len()` と一致）を先頭軸として積み上げます。
- **`unstack(a, name)`**：軸 `name` の各位置について `isel` を行い、`Array[DataArray]` に分割します。

```shiki
let parts = j.unstack(a, "channel").unwrap()
let rebuilt = j.stack(parts, a.axes[0]).unwrap()
assert j.values(rebuilt) == j.values(a)
```

## 欠損マスクの検査・加工・補間

Jiku では `valid: Array[Bool]` で欠損を管理します。欠損を扱うための専用関数が揃っています。

| 関数 | 動作 |
|---|---|
| `isnull(a)` | 欠損位置が `true` になる `Array[Bool]`（`!valid`）を返す |
| `mask(a, hide)` | `hide[i] == true` の位置を欠損（`valid[i] = false`）にする（既存の欠損も維持） |
| `where_true(a, keep)` | 各要素に述語 `keep(x)` を適用し、`false` を返した位置を欠損にする |
| `fillna(a, value)` | 欠損位置を `value` で埋め、全要素を有効（`valid = true`）にする |
| `dropna(a, name, all_missing)` | 軸 `name` の各スライスから欠損を含む位置を除去する。`all_missing == true` なら**全欠損のスライスだけ**、`false` なら**1 つでも欠損があるスライス**を除去 |
| `interpolate_na(a, name)` | 狭義単調増加の物理数値軸 `name` に沿って、両側を有効値で挟まれた欠損だけを線形補間する（端の欠損は欠損のまま） |

```shiki
let filled = j.fillna(a, -1.0).unwrap()
let interp_gap = j.interpolate_na(a, "time").unwrap()
let no_any_na = j.dropna(a, "time", false).unwrap()
let no_all_na = j.dropna(a, "time", true).unwrap()
```
