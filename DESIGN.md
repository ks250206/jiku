# jiku（軸） 設計書

初版案 · 以下の型名と操作名は設計上の候補です。実装時に対象のShikiでコンパイルと動作を確認します。

## データモデル

`DataArray` は std.numpy.NDArray、順序付きの軸、値の単位、任意の有効性マスクを束ねる。初版の値は F64。各 Axis は一意な名前、数値または文字列の一次元座標、任意の単位を持つ。マスクは値と同形状で、欠損と測定値の NaN を区別する。Dataset は複数の変数が同名の軸を共有する場合に座標の一致を検査する。

構築時に軸数、軸長、名前と座標の重複を検査する。数値座標は有限値に限り、符号付きゼロは同一点とする。自動的な近似一致は行わない。軸名や単位の不一致は対象軸と双方の値を含むエラーで返す。

## 選択と演算の規則

| 操作案 | 契約 |
|---|---|
| isel(axis, index) | 0始まりの位置で選択。範囲外はエラー |
| sel(axis, label) | 座標を完全一致で検索。単一選択はその軸を落とし、keep_dim で保持できる |
| align(a, b, mode) | 既定は exact。inner は左の順序で共通部分、outer は左の末尾に右だけの座標を順に追加 |
| reindex(axis, labels) | 指定順に再配置し、新しい座標は欠損とする |
| mean(axis) | 有効値だけを平均し、全欠損なら欠損。軸の単位を値の単位に混ぜない |
| interp(axis, labels) | 後続版で単調増加の数値軸に線形補間。範囲外は欠損 |

二項演算は軸名で順列を作り、左の軸順に右だけの軸を追加する。片側に存在しない軸だけを自動拡張する。同名軸で長さ1の座標を別の座標に複製しない。加減算前の単位換算は明示的に行う。

## 回帰テストの基準値

周波数 Hz の左座標を [100, 10]、値を [2, 4]、右座標を [10, 1]、値を [3, 5] とする。既定の加算は失敗する。inner で揃えた和は [10] に対する [7]、outer なら [100, 10, 1] に対する [欠損, 7, 欠損] となる。軸を入れ替えた二次元配列でも軸名で同じ結果を得ること。

## 実装順序

1. 構築、sel、isel、転置を実装し、転置と逆転置で座標と値が復元することを検証する。
2. 整列用のインデックス作成と値の演算を分離する。上記の例、空の共通部分、重複軸、全欠損を試す。空軸を保持できない場合は明示的な EmptyIntersection を返す。
3. NetCDF の座標変数と Zarr の次元名を変換する。名前情報しかない場合は位置座標と明示し、物理座標を推測しない。単位と欠損の往復を検証する。

参照版の NDArray は最大16次元、1,048,576要素。展開後の形状を確保前に検査する。大規模配列の遅延実行とチャンク間演算は初版の範囲外。

## Shikiとの接点

調査基準は [shiki-lang 28ed34b](https://github.com/ks250206/shiki-lang/tree/28ed34bf66755b93d4086dff5d32be8eec4098b1)。次の実装と仕様を参照し、対応ターゲットはテストを通した組み合わせだけを明記する。

- [numpy](https://github.com/ks250206/shiki-lang/blob/28ed34bf66755b93d4086dff5d32be8eec4098b1/crates/shiki-syntax/std/numpy.shiki)
- [netcdf](https://github.com/ks250206/shiki-lang/blob/28ed34bf66755b93d4086dff5d32be8eec4098b1/crates/shiki-syntax/std/netcdf.shiki)
- [zarr](https://github.com/ks250206/shiki-lang/blob/28ed34bf66755b93d4086dff5d32be8eec4098b1/crates/shiki-syntax/std/zarr.shiki)
- [crates/shiki-interpreter/tests/formats.rs](https://github.com/ks250206/shiki-lang/blob/28ed34bf66755b93d4086dff5d32be8eec4098b1/crates/shiki-interpreter/tests/formats.rs)
