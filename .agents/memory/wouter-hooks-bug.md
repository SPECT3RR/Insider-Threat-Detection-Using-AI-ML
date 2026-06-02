---
name: Wouter hooks-in-render-props bug
description: React hooks violation pattern when using wouter Route render prop syntax
---

**The bug**: Using `useLocation`, `useEffect`, or any hook inside an anonymous arrow function passed as a Route child causes "Rendered fewer hooks than expected" error.

```tsx
// WRONG — hooks inside render prop
<Route path="/">
  {() => {
    const [, setLocation] = useLocation();  // ← violates rules of hooks
    useEffect(...);
    return null;
  }}
</Route>
```

**Why:** Wouter calls the render prop function conditionally (only when route matches), so the number of hooks called varies between renders — React detects this as a violation.

**Fix:** Always extract into named components:

```tsx
function RedirectToDashboard() {
  const [, setLocation] = useLocation();  // ← fine: proper component
  useEffect(() => { setLocation("/dashboard"); }, [setLocation]);
  return null;
}

<Route path="/" component={RedirectToDashboard} />
```

**How to apply:** Any time you use wouter `<Route>` with children as a render prop, never call hooks inside that function — always extract to a named component and use `component={NamedComponent}` syntax.
