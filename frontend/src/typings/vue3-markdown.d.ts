/** The package does not ship type declarations */
declare module 'vue3-markdown' {
  import type { DefineComponent } from 'vue';

  export const VMarkdownView: DefineComponent<{ content?: string; mode?: 'light' | 'dark' }>;
  export const VMarkdownEditor: DefineComponent;
}
