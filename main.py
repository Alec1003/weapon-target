import argparse
import json

from wta_core import Algorithm, AlgorithmConfig, ProblemInstance, load_legacy_problem


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()

    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--instance-file",
        help="Legacy file containing the problem instance",
    )
    source.add_argument(
        "--input-json",
        help="JSON file containing problem payload",
    )

    parser.add_argument(
        "--population-size",
        help="The number of individuals in the population",
        type=int,
        default=250,
    )
    parser.add_argument(
        "--max-iterations",
        help="The maximum numbers of generations the algorithm will evaluate",
        type=int,
        default=20,
    )
    parser.add_argument(
        "--tournament-size",
        help="The number of individuals in a tournament expressed as a fraction of the population size",
        type=float,
        default=0.05,
    )
    parser.add_argument(
        "--selection-probability",
        help="The selection probability for the tournament rounds",
        type=float,
        default=0.5,
    )
    parser.add_argument(
        "--selection-size",
        help="The number of individuals selected for the next generation expressed as a fraction of the population size",
        type=float,
        default=0.2,
    )
    parser.add_argument(
        "--mutation-probability",
        help="The probability an individual will mutate in the mutation step",
        type=float,
        default=0.5,
    )
    parser.add_argument(
        "--mutation-method",
        help="How to perform the mutation (swap or random)",
        default="swap",
    )
    parser.add_argument(
        "--seed",
        help="Seed for the random number generator",
        type=int,
        default=0,
    )
    parser.add_argument(
        "--no-write-results",
        help="If set, do not write txt result file",
        action="store_true",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.input_json:
        with open(args.input_json, encoding="utf-8-sig") as file:
            payload = json.load(file)
        problem = ProblemInstance.from_dict(payload)
    else:
        problem = load_legacy_problem(args.instance_file)

    config = AlgorithmConfig(
        population_size=args.population_size,
        max_iterations=args.max_iterations,
        tournament_size=args.tournament_size,
        selection_probability=args.selection_probability,
        selection_size=args.selection_size,
        mutation_probability=args.mutation_probability,
        mutation_method=args.mutation_method,
        seed=args.seed,
    )
    algo = Algorithm(config=config, problem=problem)
    result = algo.run(write_results=not args.no_write_results)

    for line in result["reports"]:
        print(line)
    print("best_fitness:", result["best_fitness"])
    print("assignment:", result["assignment"])
    print("target_kill_probs:", result["target_kill_probs"])
    print("total_expected_value:", result["total_expected_value"])
    print("constraints_satisfied:", result["constraints_satisfied"])
    print("constraint_violations:", result["constraint_violations"])
    print("solve_time_sec:", result["solve_time_sec"])
    if "result_file" in result:
        print("result_file:", result["result_file"])


if __name__ == "__main__":
    main()
