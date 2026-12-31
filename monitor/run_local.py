from monitor.checks import CHECKS, run_check

def main():
    print(f"{'check':<26}{'result':<8}{'ms':>7}  reason")
    for name, check in CHECKS.items():
        result = run_check(name, check)
        label = "PASS" if result.ok else "FAIL"
        print(f"{name:<26}{label:<8}{result.ms:>7}  {result.reason}")

if __name__ == "__main__":
    main()