# jiku（軸）

Labeled multidimensional arrays and coordinate alignment for Shiki.

軸名と座標を使って多次元配列を扱います。例えば温度と周波数を軸にした測定データから、指定した温度のスペクトルを取り出し、周波数の並びを揃えて比較します。

## 使い方

[Shiki 0.10.0（28ed34b）](https://github.com/ks250206/shiki-lang/tree/28ed34bf66755b93d4086dff5d32be8eec4098b1) の Linux Interpreter で確認しています。CLI を PATH に置き、このリポジトリで `shiki test` を実行してください。利用側のプロジェクトからは `shiki add jiku --path ../jiku` で追加できます。

```shiki
import jiku as j

@test fn spectrum() {
  let f = j.numbers("周波数", [100.0, 10.0], "Hz").unwrap()
  let g = j.numbers("周波数", [10.0, 1.0], "Hz").unwrap()
  let a = j.array([f], [2.0, 4.0], "V").unwrap()
  let b = j.array([g], [3.0, 5.0], "V").unwrap()
  assert j.add(a, b).is_err()
  let sum = j.add_with(a, b, j.Outer).unwrap()
  assert sum.valid == [false, true, false]
  assert j.values(sum)[1] == 7.0
}
```

## 座標と演算

- 数値軸は `numbers`、文字列軸は `strings`、位置だけが分かる軸は `positions` で作ります。軸名と各軸内の座標は一意です。数値座標は有限値を完全一致で比較します。
- 値は行優先の F64 です。`masked(axes,values,valid,unit)` の valid は値と同じ順のフラットな真偽値配列です。false の位置の値は未定義です。NaN でも true なら測定値として扱います。最大16次元、1,048,576要素です。
- `isel(a,name,0)` は位置、`sel(a,name,j.Num(10.0))` や `sel(a,name,j.Text("A"))` はラベルで選択します。軸を残すには `isel_with` または `sel_with` の末尾に true を渡します。`transpose` は軸名配列、`reindex` は入れ替え先の Axis を取ります。
- `align`、`add`、`subtract` の既定は Exact です。`_with` 版では Inner と Outer も選べます。共通軸は左側の座標順を優先し、片側にない軸を拡張します。単位換算は呼び出し側で行います。`dataset` は変数間で共有する軸の一致を検査します。
- `mean` は欠損を除いて集計します。`interp` は単調増加の数値軸で線形補間し、範囲外や両端の値が揃わない点は欠損にします。

## ファイル形式

`to_netcdf / from_netcdf` は std.netcdf の Dataset と変換します。書出しは数値軸・位置軸の1変数で、実測値と衝突しない有限の欠損値を指定します。`to_zarr / from_zarr` は std.zarr の ZArray と変換します。Zarr v3 の dimension_names と独自属性 jiku.axis.*、jiku.valid を使います。物理座標がない場合は位置軸として読みます。順序を変えた位置軸の書出しには対応していません。

[設計書](DESIGN.md) · [NetCDF と Zarr の往復を含むテスト](tests/core.shiki)
