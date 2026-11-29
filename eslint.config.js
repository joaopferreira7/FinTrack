/**
 * Lint do frontend. As regras de segurança abaixo são as do projeto
 * (ver CLAUDE.md): a CSP fecha script-src em 'self' e nenhum dado do
 * usuário pode virar markup — o lint impede a regressão.
 */
import js from "@eslint/js";
import globals from "globals";

const proibirMarkup = {
  selector: "AssignmentExpression[left.property.name=/^(innerHTML|outerHTML)$/]",
  message: "Não use innerHTML/outerHTML: monte nós com textContent (core/dom.js).",
};

export default [
  { ignores: ["app/static/js/vendor/**"] },
  js.configs.recommended,
  {
    files: ["app/static/js/**/*.js"],
    languageOptions: {
      ecmaVersion: 2023,
      sourceType: "module",
      globals: { ...globals.browser, Chart: "readonly" },
    },
    rules: {
      "no-restricted-syntax": ["error", proibirMarkup],
      "no-restricted-properties": [
        "error",
        { property: "insertAdjacentHTML", message: "Monte nós com textContent (core/dom.js)." },
      ],
      "no-restricted-globals": ["error", { name: "eval", message: "Proibido pela CSP." }],
      "no-implied-eval": "error",
      "no-unused-vars": ["error", { argsIgnorePattern: "^_" }],
      eqeqeq: ["error", "smart"],
    },
  },
];
