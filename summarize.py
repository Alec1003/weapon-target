from wta_core import summarize_results


def main() -> None:
    for instance in range(1, 13):
        stats = summarize_results("results", instance)
        print(
            instance,
            stats["mean"],
            stats["stdev"],
            stats["max"],
            stats["min"],
        )


if __name__ == "__main__":
    main()
