import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

export default defineConfig([
    ...nextVitals,
    ...nextTs,
    {
        rules: {
            "no-console": ["error", { allow: ["warn", "error"] }],
            "@typescript-eslint/consistent-type-imports": "error",
            "@typescript-eslint/no-explicit-any": "error",
            "@typescript-eslint/no-unused-vars": [
                "error",
                {
                    argsIgnorePattern: "^_",
                    varsIgnorePattern: "^_",
                    destructuredArrayIgnorePattern: "^_",
                },
            ],
            // Tokens só pelo BFF (ADR-0011): proíbe armazenamento de credenciais no navegador.
            "no-restricted-globals": [
                "error",
                {
                    name: "localStorage",
                    message: "Não guarde dados de sessão no navegador (ADR-0011).",
                },
                {
                    name: "sessionStorage",
                    message: "Não guarde dados de sessão no navegador (ADR-0011).",
                },
            ],
        },
    },
    globalIgnores([
        ".next/**",
        "out/**",
        "build/**",
        "coverage/**",
        "storybook-static/**",
        "next-env.d.ts",
        "src/lib/api/schema.d.ts",
    ]),
]);
