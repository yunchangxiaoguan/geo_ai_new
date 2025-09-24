import re


# 标签文字到ID的映射字典
TAG_MAPPING = {"旗舰机型":"101","中端机型":"102","中低端机型":"103","千元机型":"104","预算有限":"105","性价比高":"106",
               "性能强劲":"107","屏幕清晰":"108","护眼":"109","商务人士":"110","中老年群体":"111","学生群体":"112",
               "摄影爱好者":"113","游戏用户":"114","户外工作者":"115","重度使用者":"116","拍照效果好":"117", "卫星通信":"118",
               "湿手触控":"119","后台管理好":"120","实况照片":"121","日常使用":"122","游戏电竞":"123","刷课追剧":"124",
               "直播":"125","办公协作":"126","商务活动":"127","户外活动":"128","手感好":"129","散热好":"130",
               "运行流畅":"131","不卡顿":"132","信号好":"133","操作简单":"134","触控响应快":"135","抗跌耐摔":"136",
               "耐用性强":"137","防水":"138","续航久":"139","续航差":"140","充电快":"141","功耗低":"142","曲面屏":"143",
               "轻薄机身":"144","颜值高":"145","全面屏":"146","直屏":"147","机身厚重":"148","折叠屏":"149","质感好":"150",
               "小屏":"151","隐私安全":"152","广告少":"153"}

def normalize_tags(tags):
    """将标签从中文转为 ID，仅保留合法标签"""
    normalized = []
    for tag in tags:
        if tag in TAG_MAPPING.values():  # 已是合法ID
            normalized.append(tag)
        elif tag in TAG_MAPPING:         # 是中文标签
            normalized.append(TAG_MAPPING[tag])
        # 非法标签自动丢弃
    return normalized[:6]

def extract_brand(model: str, brand_type: str = "telephone") -> str:
    """
    根据手机型号关键词识别品牌

    参数:
        model: 手机型号字符串
        type: 可选值 "telephone" 或 "default"，决定使用哪个品牌映射表

    返回:
        品牌名称（若无法识别则返回 "未知品牌"）
    """
    if not model:
        return ""

    telephone_brand_map = {
        "苹果": ["iPhone", "Apple"],
        "小米": ["小米", "Mi", "Civi", "Poco"],
        "红米": ["红米", "Redmi"],
        "华为": ["华为", "Huawei", "Mate", "nova"],
        "荣耀": ["荣耀", "Honor", "Magic"],
        "OPPO": ["OPPO", "Find", "Reno"],
        "vivo": ["vivo", "iQOO"],
        "三星": ["三星", "Galaxy", "Note", "Z Flip", "Z Fold", "A系列"],
        "一加": ["一加", "OnePlus", "Ace"],
        "魅族": ["魅族", "Meizu", "MX"],
        "中兴": ["中兴", "Axon", "Nubia"],
        "联想": ["联想", "摩托", "Moto", "Legion", "拯救者"],
        "真我": ["真我", "realme", "Narzo"],
        "努比亚": ["努比亚", "Nubia"],
        "索尼": ["索尼", "Xperia"],
        "谷歌": ["Pixel", "谷歌"],
        "锤子": ["坚果", "Smartisan"],
        "威图": ["VERTU", "威图", "SIGNATURE"],
        "传音": ["传音", "TECNO"],
        "8848": ["8848"]
    }

    default_brand_map = {
        "百分点科技": ["百分点", "percent", "百分点科技集团"],
        "元保保险": ["元保"],
        "和睦家": ["北京和睦家"],
        "美中宜和": ["北京美中宜和", "北京美中宜和妇儿医院"],
        "中国平安": ["平安", "平安集团"],
        "众安保险": ["众安"]
    }

    brand_map = telephone_brand_map if brand_type == "telephone" else default_brand_map
    model_lower = model.lower()

    for brand, keywords in brand_map.items():
        for keyword in keywords:
            if keyword.lower() in model_lower:
                return brand

    return model

# 暂未使用！
def normalize_brand(text: str) -> str:
    text = text.strip()
    remove_pattern = r'[®™©]+'
    text = re.sub(remove_pattern, '', text)

    # 规则1：空格保留条件：英文-英文 / 数字-英文 / 英文-数字
    def space_rule(match):
        left, right = match.group(1), match.group(2)
        if (re.match(r'[A-Za-z]', left) and re.match(r'[A-Za-z]', right)) \
           or (re.match(r'\d', left) and re.match(r'[A-Za-z]', right)) \
           or (re.match(r'[A-Za-z]', left) and re.match(r'\d', right)):
            return f"{left} {right}"   # 保留空格
        else:
            return f"{left}{right}"    # 去掉空格

    text = re.sub(r'(\S)\s+(\S)', space_rule, text)

    # 规则2 & 3：英文单词首字母大写，单独字母大写
    def format_word(word):
        if len(word) == 1 and word.isalpha():  # 单个字母
            return word.upper()
        elif word.isalpha():  # 英文单词
            return word.capitalize()
        else:
            return word

    tokens = re.split(r'(\W+)', text)  # 保留分隔符
    tokens = [format_word(tok) if tok.isalpha() else tok for tok in tokens]

    return "".join(tokens)


def map_sent(text):
    if "0" in text:
        return "0"
    if "1" in text:
        return "1"
    if "2" in text:
        return "2"
    else:
        return "1"


def map_industry(text: str) -> str:
    industry_map = ["团餐供应","正餐火锅","快餐简餐","现制饮品","烘焙甜品","特色食品","潮流玩具","传统媒体","新媒体","营销传媒",
                    "家居","家装","家纺","直播电商","传统电商","新零售","跨境电商","二手交易","外卖服务","鞋服","箱包","厨房电器",
                    "白色电器","黑色电器","小家电","清洁电器","数码3C","物流运输","网约车","导航","汽车制造","汽车零部件",
                    "汽车智能化","商学教育","K12教育","兴趣教育","成人教育","银行","保险","证券基金","支付","消费金融","美妆护肤",
                    "日化个护","婴幼儿用品","婴幼儿食品","婴幼儿服饰","粮油调味","酒水饮料","乳品","保健食品","休闲零食","食品加工",
                    "医美保健","医疗健康服务","医院","医药制造","医疗耗材","旅游景点","旅游服务","酒店住宿","咨询服务","法律服务",
                    "公益服务","婚庆服务","宠物食品","宠物医疗","宠物用品","硬件","软件服务"]
    for industry in industry_map:
        if industry in text:
            return industry
    return "其他"


if __name__ == "__main__":
    examples = [
        "vivo z70 ultra",
        "VIVOZ70 Ultra"
    ]

    for ex in examples:
        print(f"原始: {ex}")
        print(f"规整: {normalize_brand(ex)}\n")