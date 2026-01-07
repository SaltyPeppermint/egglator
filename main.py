#!/usr/bin/env python3
"""
Egglator: Generate Rust egg library code from JSON definitions.

JSON Format:
{
  "version": "1.0",
  "language": {
    "name": "MyLang",
    "operators": {
      "&": {"name": "And", "arity": 2},
      "|": {"name": "Or", "arity": 2},
      "Num": {"type": "i32"},
    },
    "include_symbol": true
  },
  "rewrites": {
    "rule-name": {"lhs": "(& ?a ?b)", "rhs": "(& ?b ?a)"},
    ...
  },
  "start_term": "(| (& a b) (& a a))",
  "goal_term": "a",
  "options": {
    "node_limit": 100000,
    "generate_dot": true
  }
}
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def parse_json_file(filepath: str) -> dict[str, Any]:
    """Parse a JSON definition file."""
    with open(filepath, "r") as f:
        content = f.read()
    return json.loads(content)


def validate_definition(defn: dict[str, Any], filepath: str) -> list[str]:
    """Validate a definition file and return list of errors."""
    errors = []

    if "version" not in defn:
        errors.append(f"{filepath}: missing required field 'version'")

    if "language" not in defn:
        errors.append(f"{filepath}: missing required field 'language'")
    else:
        lang = defn["language"]
        if "name" not in lang:
            errors.append(f"{filepath}: missing required field 'language.name'")
        if "operators" not in lang:
            errors.append(f"{filepath}: missing required field 'language.operators'")
        if "include_symbol" not in lang:
            errors.append(f"{filepath}: missing required field 'language.include_symbol'")

    if "rewrites" not in defn:
        errors.append(f"{filepath}: missing required field 'rewrites'")

    if "start_term" not in defn:
        errors.append(f"{filepath}: missing required field 'start_term'")

    if "goal_term" not in defn:
        errors.append(f"{filepath}: missing required field 'goal_term'")

    return errors


def apply_defaults(defn: dict[str, Any]) -> dict[str, Any]:
    """Apply default values for options."""
    if "options" not in defn:
        defn["options"] = {}
    defn["options"].setdefault("node_limit", 100000)
    defn["options"].setdefault("generate_dot", False)
    return defn


def infer_operators_from_rewrites(rewrites: dict[str, Any]) -> dict[str, Any]:
    """Infer operators from rewrite rules if not explicitly defined."""
    import re

    operators = {}

    # Pattern to match operators in s-expressions: (op arg1 arg2 ...)
    op_pattern = re.compile(r"\(([^\s()]+)")

    for rule in rewrites.values():
        lhs = rule.get("lhs", "")
        rhs = rule.get("rhs", "")

        for expr in [lhs, rhs]:
            for match in op_pattern.finditer(expr):
                op = match.group(1)
                if op.startswith("?"):
                    continue  # Skip pattern variables

                if op not in operators:
                    # Count arguments by finding matching parens
                    start = match.start()
                    depth = 0
                    args = 0
                    in_token = False

                    for i, c in enumerate(expr[start:]):
                        if c == "(":
                            depth += 1
                            if depth > 1 and not in_token:
                                args += 1
                                in_token = True
                        elif c == ")":
                            depth -= 1
                            in_token = False
                            if depth == 0:
                                break
                        elif c == " " and depth == 1:
                            in_token = False
                        elif c not in " ()" and depth == 1 and not in_token:
                            args += 1
                            in_token = True

                    # Generate a valid Rust identifier name
                    name = op.replace("&", "And").replace("|", "Or").replace("+", "Add")
                    name = name.replace("-", "Sub").replace("*", "Mul").replace("/", "Div")
                    name = name.replace("!", "Not").replace("^", "Xor").replace("~", "Neg")
                    if not name[0].isalpha() and name[0] != "_":
                        name = "Op" + name
                    name = name.title().replace(" ", "")

                    operators[op] = {"name": name, "arity": args}

    return operators


def generate_rust_code(definition: dict[str, Any]) -> str:
    """Generate Rust code from a merged definition."""
    lang = definition.get("language", {})
    lang_name = lang.get("name", "EggLang")
    operators = lang.get("operators", {})
    include_symbol = lang.get("include_symbol", True)

    rewrites = definition.get("rewrites", {})
    start_term = definition.get("start_term")
    goal_term = definition.get("goal_term")
    options = definition.get("options", {})

    # Infer operators if not provided
    if not operators:
        operators = infer_operators_from_rewrites(rewrites)

    lines = []

    # Imports and type aliases
    lines.append("use egg::*;\nuse egg::rewrite as rw;\n")
    lines.append(f"type EGraph = egg::EGraph<{lang_name}, ()>;")
    lines.append(f"type Rewrite = egg::Rewrite<{lang_name}, ()>;\n")

    # Language definition
    lines.append(f"define_language! {{\n    pub enum {lang_name} {{")

    for op, info in operators.items():
        # Check if this is a primitive type (has "type" key) or an operator (has "arity" key)
        if "type" in info:
            # Primitive type: e.g., "Num": {"type": "i32"}
            rust_type = info["type"]
            lines.append(f"        {op}({rust_type}),")
        else:
            # Operator: e.g., "&": {"name": "And", "arity": 2}
            name = info["name"]
            arity = info["arity"]
            # Escape the operator string for Rust
            op_escaped = op.replace("\\", "\\\\").replace('"', '\\"')
            lines.append(f'        "{op_escaped}" = {name}([Id; {arity}]),')

    if include_symbol:
        lines.append("        Symbol(Symbol),")

    lines.append("    }\n}\n")

    # Rewrite rules function
    lines.append("fn get_rules() -> Vec<Rewrite> {\n    vec![")

    for rule_name, rule in rewrites.items():
        lhs = rule.get("lhs", "")
        rhs = rule.get("rhs", "")
        # Escape for Rust strings
        lhs_escaped = lhs.replace("\\", "\\\\").replace('"', '\\"')
        rhs_escaped = rhs.replace("\\", "\\\\").replace('"', '\\"')
        lines.append(f'        rw!("{rule_name}"; "{lhs_escaped}" => "{rhs_escaped}"),')

    lines.append("    ]\n}\n")

    # Main function
    lines.append("fn main() {")

    if start_term:
        start_escaped = start_term.replace("\\", "\\\\").replace('"', '\\"')
        lines.append(f'    let expr: RecExpr<{lang_name}> = "{start_escaped}".parse().unwrap();')

    if goal_term:
        goal_escaped = goal_term.replace("\\", "\\\\").replace('"', '\\"')
        lines.append(f'    let goal: RecExpr<{lang_name}> = "{goal_escaped}".parse().unwrap();')

    lines.append("    let rules = get_rules();\n")

    node_limit = options.get("node_limit", 100000)

    lines.append(f"    let runner: Runner<{lang_name}, (), ()> = Runner::default()")
    lines.append(f"        .with_node_limit({node_limit})")

    if start_term:
        lines.append("        .with_expr(&expr)")
    if goal_term:
        lines.append("        .with_expr(&goal)")

    lines.append("        .run(&rules);\n")

    if start_term and goal_term:
        lines.append("    let expr_id = runner.egraph.find(runner.roots[0]);")
        lines.append("    let goal_id = runner.egraph.find(runner.roots[1]);\n")
        lines.append("    if expr_id == goal_id {")
        lines.append('        println!("Expressions are equivalent!");')
        lines.append("    } else {")
        lines.append('        println!("Expressions are NOT equivalent.");')
        lines.append("    }\n")

    lines.append('    println!("{}", runner.report());')

    if options.get("generate_dot", False):
        lines.append('    runner.egraph.dot().to_dot("egraph.dot").unwrap();')

    lines.append("}")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Generate Rust egg library code from JSON definitions.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("file", help="JSON definition file to process")
    parser.add_argument("-o", "--output", help="Output file (default: stdout)")

    args = parser.parse_args()

    # Parse and validate input file
    try:
        defn = parse_json_file(args.file)
    except FileNotFoundError:
        print(f"Error: File not found: {args.file}", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON in {args.file}: {e}", file=sys.stderr)
        sys.exit(1)

    errors = validate_definition(defn, args.file)
    if errors:
        for error in errors:
            print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)

    # Apply defaults
    defn = apply_defaults(defn)

    # Generate Rust code
    rust_code = generate_rust_code(defn)

    # Output
    if args.output:
        Path(args.output).write_text(rust_code)
        print(f"Generated: {args.output}", file=sys.stderr)
    else:
        print(rust_code)


if __name__ == "__main__":
    main()
