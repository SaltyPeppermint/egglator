# Egglator

Generate Rust [egg](https://egraphs-good.github.io/) library code from JSON definitions.

## Usage

```bash
uv run python main.py <file.json> [-o output.rs]
```

## JSON Format

All fields are required except `options` (which has defaults).

```json
{
  "version": "1.0",
  "language": {
    "name": "SliceLang",
    "operators": {
      "&": {"name": "And", "arity": 2},
      "|": {"name": "Or", "arity": 2},
      "Num": {"type": "i32"}
    },
    "include_symbol": true
  },
  "rewrites": {
    "commute-and": {"lhs": "(& ?a ?b)", "rhs": "(& ?b ?a)"},
    "commute-or": {"lhs": "(| ?a ?b)", "rhs": "(| ?b ?a)"},
    "destruct-and": {"lhs": "(& ?a ?a)", "rhs": "?a"},
    "destruct-or": {"lhs": "(| ?a ?a)", "rhs": "?a"}
  },
  "start_term": "(| (& a b) (& a a))",
  "goal_term": "a",
  "options": {
    "node_limit": 100000,
    "generate_dot": true
  }
}
```

### Required Fields

| Field | Description |
|-------|-------------|
| `version` | Schema version (currently `"1.0"`) |
| `language.name` | Name of the generated Rust enum |
| `language.operators` | Map of operators/primitives (can be empty) |
| `language.include_symbol` | Whether to include `Symbol(Symbol)` variant |
| `rewrites` | Map of rewrite rules (can be empty) |
| `start_term` | Starting s-expression |
| `goal_term` | Goal s-expression to check equivalence |

### Operators

Operators are defined in `language.operators`. Order in JSON is preserved in generated Rust code. `Symbol` is always last if `include_symbol` is true.

**Operator with arity** (generates `[Id; N]`):
```json
"&": {"name": "And", "arity": 2}
```

**Primitive type**:
```json
"Num": {"type": "i32"}
```

### Options (with defaults)

| Option | Default | Description |
|--------|---------|-------------|
| `node_limit` | `100000` | Maximum nodes in e-graph |
| `generate_dot` | `false` | Generate `egraph.dot` file |
