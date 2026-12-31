import { defineConfig } from 'astro/config'
import starlight from '@astrojs/starlight'
import shiki from './src/grammar.mjs'

export default defineConfig({
  site: 'https://ks250206.github.io',
  base: process.env.SHIKI_BASE || '/',
  trailingSlash: 'always',
  integrations: [
    starlight({
      title: 'Jiku',
      description: '軸名と座標で測定データを切り出し比較する Shiki 用多次元配列ライブラリ Jiku（軸）の公式ガイド',
      locales: { root: { label: '日本語', lang: 'ja' } },
      favicon: '/mark.svg',
      logo: { src: './public/mark.svg', alt: '' },
      social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/ks250206/jiku' }],
      customCss: ['./src/styles/theme.css'],
      expressiveCode: { shiki: { langs: [shiki] } },
      sidebar: [
        { label: 'ガイド', items: ['guide/start', 'guide/selection', 'guide/operations'] },
        { label: 'リファレンス', items: ['reference/api'] },
      ],
    }),
  ],
})
