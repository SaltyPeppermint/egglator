use egg::*;
use egg::rewrite as rw;

type EGraph = egg::EGraph<SliceLang, ()>;
type Rewrite = egg::Rewrite<SliceLang, ()>;

define_language! {
    pub enum SliceLang {
        "&" = And([Id; 2]),
        "|" = Or([Id; 2]),
        Num(i32),
        Symbol(Symbol),
    }
}

fn get_rules() -> Vec<Rewrite> {
    vec![
        rw!("commute-and"; "(& ?a ?b)" => "(& ?b ?a)"),
        rw!("commute-or"; "(| ?a ?b)" => "(| ?b ?a)"),
        rw!("destruct-and"; "(& ?a ?a)" => "?a"),
        rw!("destruct-or"; "(| ?a ?a)" => "?a"),
        rw!("distrib-or"; "(| ?a (& ?b ?c))" => "(& (| ?a ?b) (| ?a ?c))"),
        rw!("simplify"; "(| ?a (& ?a ?b))" => "?a"),
    ]
}

fn main() {
    let expr: RecExpr<SliceLang> = "(| (& a b) (& a a))".parse().unwrap();
    let goal: RecExpr<SliceLang> = "a".parse().unwrap();
    let rules = get_rules();

    let runner: Runner<SliceLang, (), ()> = Runner::default()
        .with_node_limit(100000)
        .with_expr(&expr)
        .with_expr(&goal)
        .run(&rules);

    let expr_id = runner.egraph.find(runner.roots[0]);
    let goal_id = runner.egraph.find(runner.roots[1]);

    if expr_id == goal_id {
        println!("Expressions are equivalent!");
    } else {
        println!("Expressions are NOT equivalent.");
    }

    println!("{}", runner.report());
    runner.egraph.dot().to_dot("egraph.dot").unwrap();
}