import coreWebVitals from "eslint-config-next/core-web-vitals";

/** @type {import("eslint").Linter.Config[]} */
const eslintConfig = [
  ...coreWebVitals,
  {
    name: "kopya-tespit/hook-pragmatics",
    rules: {
      // Mevcut mount / seçim senkronu desenleri; ileride useSyncExternalStore / useCallback ile sadeleştirilebilir
      "react-hooks/set-state-in-effect": "off",
    },
  },
];

export default eslintConfig;
