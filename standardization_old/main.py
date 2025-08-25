from dataclasses import asdict
from config import StandardizationConfig
from standardizer import ImprovedBrandProductStandardizer

if __name__ == "__main__":
    config = StandardizationConfig()
    std = ImprovedBrandProductStandardizer(config)

    result = std.standardize("samsung", "s24 ultra")
    print(asdict(result))

    result = std.standardize(None, "mate 70 pro")
    print(asdict(result))

    print(std.get_metrics())