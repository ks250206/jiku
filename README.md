# jiku（軸）

Labeled multidimensional arrays and coordinate alignment for Shiki.

軸名と座標を使って多次元配列を扱います。例えば温度と周波数を軸にした測定データから、指定した温度のスペクトルを取り出し、周波数の並びを揃えて比較します。

## 使い方

[Shiki 0.13.0 開発版（51c83cb）](https://github.com/ks250206/shiki-lang/tree/51c83cb45101867aadb9c1361a2b77a87b8ce948) の Linux Interpreter で確認しています。CLI を PATH に置き、このリポジトリで `shiki test` を実行してください。利用側のプロジェクトからは `shiki add jiku --path ../jiku` で追加できます。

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

## 0.2 の計算と選択

| 用途 | 関数と規則 |
|---|---|
| 選択 | slice は数値範囲の両端を含みます。select は指定ラベル順、take は0始まりの位置順、nearest は同距離なら先頭を採用します |
| 軸の変更 | rename、swap_dims、squeeze、expand_dims。expand_dims は先頭に指定した軸を追加し、その長さに値を複製します |
| 結合 | concat は既存軸、stack は新しい先頭軸で結合します。unstack で軸を分割できます。concat する物理座標は重複できません |
| 変数の統合 | merge は同名の軸だけを整列します。combine_first は外部結合し、有効な左の値を優先します |
| 演算 | mul、div、pow、scale、offset、map、zip_with、clip、convert。map は単位を維持し、zip_with は出力単位を指定します |
| 集約 | sum、min、max、mean、median、variance、stddev、aggregate、reduce。分散・標準偏差は母集団基準です。Count 以外は有効値がないと欠損です |
| 欠損 | isnull、mask、where_true、fillna、dropna、interpolate_na。dropna の最後の引数が true なら全欠損だけ、false なら欠損を含む位置を除きます |
| 時系列 | timestamps は ISO 時刻を Unix ミリ秒にします。resample は左閉右開の固定幅でデータがある区間だけ返します。rolling は末尾を現在位置とする窓で、最小有効数を指定します |
| グループ | groupby は座標ごとの文字列ラベルで集計します。順序は初出順です |
| 科学計算 | integrate は台形則、differentiate は内部で3点差分、端で片側差分を使います。spectrum は1次元の等間隔データから実 FFT の未正規化振幅を返します |
| 線形代数 | dot は指定軸で積の有効値を合計します。matmul は内側の軸名と座標が一致し、欠損のない2次元配列用です |

乗除算・べき乗・分散・微積分では単位の倍率と SI 基本次元を合成し、同じ次元の指数を相殺します。例えば V と A の積は convert で W に変換できます。温度などオフセットのある値は先に K などへ変換してください。時刻座標は基準時刻を除いた単位で微積分し、FFT では座標差を秒へ換算します。

## 型とメモリ

- labeled は値の型と文字列属性を保存します。at で座標指定し、map_values で型を変換します。numeric に F64 への変換関数を渡すと DataArray の演算に進めます。整数や複素数を変換する際の精度と投影方法は利用者が選びます。
- chunks(count, load) は呼び出すまでデータを読みません。map_chunks で変換を登録し、chunk で個別取得、fold_chunks で逐次集計します。上限は1チャンクごとに適用します。再取得時は再計算します。チャンク境界をまたぐ窓には fold_rolling が使えます。
- [操作別の例](tests/operations.shiki) と [周波数解析](examples/spectrum/src/main.shiki) を参照してください。周波数解析は Linux の Interpreter と Native で確認しました。

### 座標・欠損値の扱い

- 位置軸を select、take、slice、dropna で抽出すると0始まりに振り直します。補間、微積分、resample、spectrum には位置軸ではなく数値座標を指定してください。resample は1点から使えます。浮動小数点で区間境界を表現できない場合はエラーです。
- map_values は欠損の格納値にも変換関数を適用します。欠損を処理せず代替値を入れるときは map_valid に変換関数、代替値、単位を渡します。
- Zarr の有効性マスクは全件有効なら省略します。欠損がある場合は各バイトの下位から順に8要素を格納し、Base64 で記録します。従来の真偽値配列も読み込めます。座標やマスクを含むメタデータが64 KiBを超える場合は書き出し前にエラーになります。

## 表と複数変数の扱い

~~~shiki
import jiku as j

@test fn measurements() -> Result[Unit, String] {
  let a = j.from_csv("t,site,v\n1,A,1\n1,B,3\n2,B,5\n", ["t", "site"], "v", "V")?
  let ds = j.bundle([("voltage", a), ("total", j.sum(a, "site")?)])?
  let only_b = j.select_dataset(ds, "site", [j.Text("B")])?
  assert j.values(j.variable(only_b, "voltage")?) == [3.0, 5.0]
  Ok(())
}
~~~

- `bundle` は共有軸の座標と単位を検証します。`select_dataset` は指定した軸を持つ変数を選択し、他の変数を保持します。`map_dataset` で変数ごとに計算できます。`encode_dataset` と `decode_dataset` は軸、位置軸の区別、値、単位、欠損マスクを JSON で保存・復元します。有限値が対象です。
- `from_frame` と `to_frame` で std.data の表と相互変換できます。`from_csv` と `to_csv` は文字列、`from_parquet` と `to_parquet` はバイト配列を扱います。1行が1つの座標組です。初出順に軸を作り、重複はエラー、存在しない組は欠損になります。CSV の型推論で先頭のゼロが消える識別子は、文字列型を指定した DataFrame を使ってください。表形式の読み戻し時に軸の単位や位置軸の情報は復元されません。
- `read_csv_files` は指定順に読み、指定した軸で連結します。`from_hdf5` は数値データセットの形を検証します。書き出しには Python と h5py を使い、`python tools/hdf5_export.py data.json out.h5` で変数別に values・valid・axes と属性 unit を出力します。[入出力例](examples/exchange/src/main.shiki) と [実行手順](tests/exchange.py)
- `stack_dims` は隣接した複数軸を位置軸にまとめます。`unstack_dims` には元の軸を順番どおりに渡します。
- `quantile` は線形補間、`weighted_mean` は非負の重み、`correlation` は同じ軸を持つ配列の Pearson 相関です。後者2つは両方有効な観測を使い、全体の値を返します。`calendar` はタイムゾーンを指定し、年・年月・曜日別に集計します。
- `fold_rolling` は直前の窓に必要な部分を保持します。現在のチャンクと保持部分の合計を1配列の上限以内にしてください。`aggregate_chunks` は中央値以外の統計量を1回の走査で計算します。`transform_chunks` は Scale・Shift・Square・Root の列を遅延実行し、中間配列を作らず各要素に順番に適用します。最後の引数が true なら par_map を使います。[検証例](tests/dataset.shiki)

## API と互換性

[公開 API 一覧](API.md) と [変更履歴](CHANGELOG.md) を参照してください。既存の Result 戻り値を保ち、必要な箇所で `context("load", result)` を使うと、ライブラリ名、操作名、元のエラーを持つ Failure に変換できます。

`shiki test` でテストを実行します。`python tools/quality.py` は API 一覧と実装の一致を検査し、[性能測定用の例](examples/performance/src/main.shiki) を Interpreter で測定します。中央値が設定した上限を超えると失敗します。実行環境の差を考慮した粗い検査です。公開 API の変更時は互換性と移行方法を確認して変更履歴に記載し、`python tools/quality.py --update` で一覧を更新します。将来廃止する API は削除前に代替手段を案内します。
