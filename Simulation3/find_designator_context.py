P = r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\epru_x\74CNN-BRD.epru"

def main():
    lines = []
    with open(P, encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f, 1):
            lines.append(line.rstrip("\n"))
            if len(lines) > 9:
                lines.pop(0)
            if '"key":"Designator","value":"U10001"' in line:
                for n, l in enumerate(lines, i - len(lines) + 1):
                    print(n, l[:1000])
                return

if __name__ == "__main__":
    main()
