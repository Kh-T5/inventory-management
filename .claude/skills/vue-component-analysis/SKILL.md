---
name: vue-component-analysis
description: Analyze Vue 3 component structure in client/src (views/ and components/) and suggest performance and code-reuse optimizations. Use when asked to analyze, audit or optimize Vue components, find duplicated logic in views, or find composable or component extraction candidates. Read-only: reports findings and does not edit files unless asked.
---

# Vue Component Analysis

Read-only audit of Vue 3 SFCs in `client/src/views/` and `client/src/components/`. Report findings only. Do not edit, create or commit files unless the user explicitly asks for fixes.

## Scope
- Default: every `.vue` file in both directories, or only the files the user names.
- Read each file fully (template, script, style) before judging it.

## Checklist
1. **Size**: template >300 lines or script logic >150 lines → extract a child component or composable. (high)
2. **Duplicated logic across views**: repeated `formatDate`, currency symbol, number/percent formatting, or status-class maps → composable or util in `composables/` or `utils/`. (med)
3. **computed vs methods**: a method that derives data from refs and is called several times per render (e.g. `getX('a')` in the template) → `computed`. (med)
4. **v-for keys**: `:key="index"` or `:key="idx"` → use a stable id or sku. (high)
5. **Watchers that are computed**: `watch(a, () => { b.value = f(a.value) })` where `b` is pure derived state → `computed`. (low)
6. **Loading/error states**: async load without `loading` and `error` refs, or no `v-if` / `v-else-if` for them in the template. (high)
7. **i18n**: user-visible strings, including `catch` error messages, not wrapped in `t()`. (med)
8. **Debug leftovers**: `console.log` or `console.debug` in components. (low)
9. **Heavy work in templates**: filter, sort, `new Date` or `toLocaleString` inside `{{ }}` or `v-for` → precompute in `computed`. (med)
10. **Composables created in helpers**: `useI18n()` called inside a function instead of `setup()`. (low)
11. **Unneeded refetch**: a watcher reloads data that does not depend on the changed filter. (med)
12. **Correctness hazards seen while reading**: division by zero in percentages, unvalidated dates. (high)

## Severity
- high: correctness bug, broken key or reactivity, missing loading/error state, or a threshold far exceeded
- med: duplication or per-render cost
- low: style, naming, leftover debug code

## Output Format
Group by file:

```
### client/src/views/Example.vue
- [high] <finding> (line N). Suggested change: <concrete change>
- [med] ...
```

Skip files with no findings and list them in one final line. End with:

```
## Top 3 reuse opportunities
1. <name>: <files sharing it> → <proposed path, e.g. composables/useFormatters.js>
2. ...
3. ...
```

## Rules
- Cite line numbers from the file as read.
- Do not invent findings. If unsure, mark the item "verify".
- Suggestions must be concrete: name the function, the new file path, and the code shape.
- Keep the report to findings; no edits.
