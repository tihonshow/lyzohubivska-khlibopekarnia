// @ts-check
import { defineConfig } from 'astro/config';

import tailwindcss from '@tailwindcss/vite';

import sitemap from '@astrojs/sitemap';

// https://astro.build/config
export default defineConfig({
  // GitHub Pages project site — sitemap.xml, canonical links and
  // Open Graph URLs all derive from this. Replace with a real custom
  // domain later if one is set up.
  site: 'https://tihonshow.github.io',
  base: '/lyzohubivska-khlibopekarnia/',

  vite: {
    plugins: [tailwindcss()]
  },

  integrations: [sitemap()]
});