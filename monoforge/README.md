# MonoForge 用の OrcaSlicer

[MonoForge](https://github.com/aziogroup/mono-forge)(自作ツールチェンジャー機の自前クラウド)から CLI で呼ぶための、OrcaSlicer の Fork。
本家は [OrcaSlicer/OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer)。ライセンスは本家と同じ AGPL-3.0。

## ブランチ

| ブランチ | 中身 |
|---|---|
| `main` | 本家の `main` をそのまま追う。ここには何もコミットしない(GitHub の「Sync fork」で更新する) |
| `monoforge` | 実際に使うブランチ。本家の安定版タグ(今は `v2.4.2`)の上に、自分たちの変更を積む |

本家の `v2.4.2` との違いは、このフォルダー、`.github/workflows/monoforge_linux.yml`、下の「変更の記録」にあるパッチだけ。

本家のファイルで触っているのは 2 つ:

- `src/slic3r/GUI/PartPlate.cpp`: 下のクラッシュ修正
- `.github/workflows/build_orca.yml`: ビルド後に流す外部の回帰テスト([orca-test-repo](https://github.com/OrcaSlicer/orca-test-repo))を、`monoforge/ORCA_TEST_REPO_REF` のコミットに固定する 2 行。このテストは本家の `main` に合わせて更新され続けるので、固定しないと古いバージョンの上では落ちる

## ビルドとリリース

`monoforge` ブランチへ push(または PR)すると、`MonoForge build (Linux)` が走る。
本家のビルド手順(`build_check_cache.yml` → `build_deps.yml` → `build_orca.yml`)を Linux x86_64 だけ呼んでいる。
依存ライブラリーのビルドはキャッシュされるので、時間がかかるのは `deps/` を変えたときと初回だけ。

ビルドのあと `CLI rotate regression` が、できた AppImage で回転付きのスライスを 1 回流す(下のクラッシュ修正の確認。比較のために本家の配布物でも同じことをして、落ちることを記録する)。

リリースを出すには、`monoforge/RELEASE` のタグ名を上げて `monoforge` へマージする。
ビルドが通ると、その名前のリリースが無ければ作られて、AppImage が載る。

- タグ名は `v<本家のバージョン>-mf.<連番>`(例 `v2.4.2-mf.1`)
- AppImage のファイル名は本家と同じ `OrcaSlicer_Linux_AppImage_Ubuntu2404_V<バージョン>.AppImage`

## MonoForge から使う

```sh
ORCA_REPO=aziogroup/mono-forge-slicer ORCA_TAG=v2.4.2-mf.1 ORCA_VERSION=2.4.2 \
  scripts/setup-orca.sh /opt/orca-slicer
```

## 本家の新しいバージョンに上げる

1. GitHub の画面で `main` を「Sync fork」する(タグは `git fetch upstream --tags && git push origin --tags` で持ってくる)
2. `monoforge` に新しいタグをマージする: `git checkout monoforge && git merge v2.5.0`
3. コンフリクトを直して、`monoforge/RELEASE` を `v2.5.0-mf.1` に、`monoforge/ORCA_TEST_REPO_REF` を新しいバージョンのリリース日時点の orca-test-repo のコミットにして PR を出す

自分たちの変更は、本家のファイルを直接書き換えるより、できるだけ新しいファイルやオプションとして足す。マージのたびのコンフリクトが減る。

## 変更の記録

- `v2.4.2-mf.1`: 本家 `v2.4.2` + ビルドとリリースの仕組み + 次の修正
  - CLI で `--rotate` / `--rotate-x` / `--rotate-y` を付けると SIGSEGV で落ちるのを修正(`src/slic3r/GUI/PartPlate.cpp` の `PartPlate::check_outside`)。
    回転のあと物体がベッドより下にはみ出した状態で配置の計算に入ると、画面(`Plater`)から造形高さを取りに行くが、CLI には画面が無いので null を触っていた。
    CLI のときはプレート自身の高さを使うようにした。同じファイルの他の場所は、もともと `m_plater` が null かを見ている
