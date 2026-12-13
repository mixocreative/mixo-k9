# Start here

**What this is:** mixoK9, a browser editor where a person makes their own dog and exports it for 3D printing.
Contracts are in [TECHNICAL_SPECIFICATION.md](TECHNICAL_SPECIFICATION.md) (§NN), build order in
[BUILD-PLAN.md](BUILD-PLAN.md), reasons in [DECISIONS.md](DECISIONS.md). The code is at **Gate 0**: an empty app
that passes its guards.

## Run it

Node 24 (`.nvmrc`). Versions are exact in `package.json` (`.npmrc` sets `save-exact`) and `package-lock.json`.

```sh
npm ci
npm run dev        # http://localhost:5173/mixo-k9/
```

## Check a change

```sh
npm run build      # type-check, then the production build
npm test           # unit tests (Vitest)
```

## Deploy

The site is built for the subpath `/mixo-k9/` (Vite `base`), for `https://mixocreative.github.io/mixo-k9/`.

- **Not deployed yet.** `.github/workflows/deploy.yml` runs only when started by hand, and GitHub Pages is not
  enabled. **The owner must enable it**: repo Settings → Pages → Source "GitHub Actions". The repo is private, so
  check what the plan allows and that publishing is wanted (spec §01: served assets are public). Then run the
  workflow from the Actions tab, and add the `push` trigger once it has passed.
- Until then, check the subpath build locally: `npm run build && npm run preview`, open
  `http://localhost:4173/mixo-k9/`.

## Tool versions

The lockfile is the truth; this table is the copy BUILD-PLAN "Toolchain" asks for. Change both in one commit.

| Tool | Version | Used for |
| --- | --- | --- |
| Node | 24 LTS (built on 24.22.3, npm 11.19.1) | everything |
| TypeScript | 7.0.2 | type-check (`tsc --noEmit`) |
| Vite / @vitejs/plugin-react | 8.4.2 / 6.3.1 | dev server, build |
| React, react-dom | 19.3.1 | panels |
| Vitest | 5.1.2 | unit tests |
| Playwright (`@playwright/test`) | 1.66.0 | stage walk, WebGL probe |
| ajv | 8.20.0 | JSON Schema 2020-12 |
| zustand | 5.1.0 | stores |
| Babylon.js (`@babylonjs/core`, `@babylonjs/loaders`) | 9.39.0 | viewport |
| manifold-3d | 4.0.0 | pinned now, first used at Gate A |
| glTF-Transform (`@gltf-transform/core`) | 4.5.1 | pinned now, first used at Gate A |
| gltfpack | 1.3.0 | pinned now, first used at Gate A |
| Fonts (`@fontsource/atkinson-hyperlegible-next`, `@fontsource/roboto-mono`) | 5.3.1 | bundled faces |

## Gate 0 assumptions

Where the spec was open, the simplest reading was taken. Each is a choice to confirm or change, not a decision.

1. **Whole toolchain pinned in the first commit**, including the three packages nothing imports until Gate A
   (BUILD-PLAN says "pinned in Gate 0"). Only `@gltf-transform/core` of glTF-Transform is installed; its
   `functions` and `extensions` packages are added by the gate that first needs them.
2. **`BOUNDS_TOL_MM` is the function `boundsTolMm(sizeMm)`** in `src/engine/limits.ts`, because its value
   (max of 0.1 % and 0.02 mm) depends on the size being checked.
