import os
import json
from config import StandardizationConfig
from standardizer import ImprovedBrandProductStandardizer

def main():
    config = StandardizationConfig()
    std = ImprovedBrandProductStandardizer(config)
    # if os.path.exists("标准品牌名3.csv"):
    #     std.load_brand_data("标准品牌名3.csv")
    # if os.path.exists("标准产品名3.csv"):
    #     std.load_product_data("标准产品名3.csv")

    # result = std.standardize("华为", "Mate 40 Pro")
    # print("标准化结果:", result.final_result)
    # print("详细步骤:", json.dumps(result.process_steps, ensure_ascii=False, indent=2))

    # batch_results = std.batch_standardize([
    #     ("华为", "Mate 40 Pro"),
    #     ("小米", "12S Ultra"),
    #     ("Apple", "iPhone 13 Pro"),
    #     ("三星", "Galaxy S22")
    # ])
    # for r in batch_results:
    #     print(f"{r.input_brand} {r.input_product} -> {r.final_result}")

    # print("性能指标:", json.dumps(std.get_metrics(), ensure_ascii=False, indent=2))
    std.load_brand_data('标准品牌名转置.csv')
    # std.add_single_product_alias("上海华美医疗美容医院","植发","微针植发")
    # std.add_single_brand_alias('上海华美医疗美容医院','上海华美医疗美容医院')

if __name__ == "__main__":
    main()