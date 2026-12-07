// @ts-check
import { defineConfig } from 'astro/config';

// Static output only. City and question pages ship no WebGL and stay under
// the script budget in v3/docs/BRIEF.md section 6.
export default defineConfig({
  output: 'static',
});
