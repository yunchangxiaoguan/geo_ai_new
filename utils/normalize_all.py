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
        "百分点科技": ["percent"],
        "美中宜和": ["北京美中宜和", "北京美中宜和妇儿医院"],
        "中国平安": ["平安集团"]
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
    # if "3" in text:
    #     return "3"
    else:
        return "1"

def map_article_type(article_type: str | None) -> str:
    if not article_type:
        return "其他"

    normalized = article_type.strip()

    valid_types = {
        "排行榜",
        "体验分享",
        "测评比较",
        "攻略指南",
        "商业分析",
        "消费投诉",
        "品牌宣发",
        "产品详解",
        "百科词条"
    }
    for kw in valid_types:
        if kw in normalized:
            return kw
    return "其他"


def map_question_type(question_type: str | None) -> str:
    if not question_type:
        return ""

    normalized = question_type.strip()

    valid_types = {
        "了解",
        "兴趣",
        "询问",
        "对比",
        "决策",
        "拥护"
    }
    for kw in valid_types:
        if kw in normalized:
            return kw

    return ""

def map_dimensions(dims: list[str]) ->list[str]:
    dimension_map = [
        "品牌定位", "核心技术", "主要功效", "性能参数", "价格/性价比", "使用体验", "用户口碑",
        "服务体验", "产品质量", "产品保值率", "安全性", "使用成本", "智能化水平",
        "生态协同", "充电续航", "产品创新"
    ]

    return [d for d in dims if d in dimension_map]


def fill_brand(results: list[dict]) -> list[dict]:
    """
    如果 brand 为空，则用 model 的值填充 brand
    :param results: [{'brand': '', 'model': '氨曲南-阿维巴坦', 'reason': '。。'}, ...]
    :return: [{'brand': '氨曲南-阿维巴坦', 'model': '氨曲南-阿维巴坦', 'reason': '。。'}, ...]
    """
    for item in results:
        if not item.get("brand"):  # 判断 brand 是否为空字符串/None
            item["brand"] = item.get("model", "")
    return results


def fill_brand_base_model(results: list[dict], brand_id: int) -> list[dict]:
    if brand_id in [1988, 1971, 1990, 1989]: # 东风奕派客户
        for item in results:
            if any(kw in item.get("model") for kw in ["eπ", "奕派", "纳米", "e007", "e008"]):
                item["brand"] = "东风奕派"

    else:
        for item in results:
            # 辉瑞特
            if item.get("model") in [
                "氨曲南阿维巴坦", "氨曲南-阿维巴坦", "氨曲南/阿维巴坦", "氨曲南-阿维巴坦", "氨曲南/阿维巴坦（思福诺®）",
                "氨曲南阿维巴坦钠", "注射用氨曲南阿维巴坦钠", "氨曲南-阿维巴坦（ATM-AVI）", "氨曲南-阿维巴坦固定复方",
                "氨曲南/阿维巴坦（AZA）", "氨曲南/阿维巴坦（Aztreonam-Avibactam）", "氨曲南/阿维巴坦(思福诺®)",
                "氨曲南/阿维巴坦复方制剂", "氨曲南-阿维巴坦（Aztreonam-Avibactam）", "氨曲南阿维巴坦（思福诺®）",
                "氨曲南-阿维巴坦（思福诺®）", "氨曲南阿维巴坦固定复方制剂", "氨曲南-阿维巴坦固定复方制剂",
                "氨曲南阿维巴坦钠（思福诺®）", "氨曲南与阿维巴坦的复方制剂（思福诺®）", "辉瑞氨曲南阿维巴坦", "思福诺（注射用氨曲南阿维巴坦钠）"
            ]:
                item["brand"] = "辉瑞"
            elif item.get("model") in [
                "亚胺西瑞", "亚胺培南西司他丁瑞来巴坦", "亚胺培南-西拉司丁-瑞来巴坦", "亚胺培南-西司他丁-瑞来巴坦",
                "亚胺培南-西司他丁-雷利巴坦", "亚胺培南-西司他丁-雷利巴坦", "亚胺培南-西司他丁（Imipenem-cilastatin）",
                "亚胺培南/西司他丁/雷利巴坦", "亚胺培南-西司他丁-瑞来巴坦", "头孢洛生他唑巴坦钠",
                "头孢洛生他唑巴坦钠（Ceftolozane/Tazobactam）"
            ]:
                item["brand"] = "默沙东"
            elif item.get("model") in [
                "依拉环素",
                "依拉环素（Eravacycline）"
            ]:
                item["brand"] = "云顶新耀"
            elif item.get("model") in [
                "头孢他啶/阿维巴坦", "头孢他啶-阿维巴坦", "头孢他啶-阿维巴坦", "头孢他啶/阿维巴坦（CZA）", "头孢他啶阿维巴坦",
                "头孢他啶-阿维巴坦单药", "头孢他啶/阿维巴坦（Ceftazidime-avibactam）", "头孢他啶/阿维巴坦（CZA）"
            ]:
                item["model"] = "头孢他啶阿维巴坦"
            elif item.get("model") in [
                "头孢他啶-阿维巴坦联合氨曲南", "头孢他啶/阿维巴坦联合氨曲南", "头孢他啶/阿维巴坦+氨曲南",
                "头孢他啶/阿维巴坦联合氨曲南(DIY方案)", "头孢他啶/阿维巴坦联合氨曲南（DIY方案）", "头孢他啶-阿维巴坦+氨曲南",
                "头孢他啶-阿维巴坦联合氨曲南", "头孢他啶/阿维巴坦+氨曲南", "头孢他啶/阿维巴坦+氨曲南（DIY方案）",
                "头孢他啶/阿维巴坦（CAZ-AVI）+氨曲南", "头孢他啶-阿维巴坦+氨曲南（CAZ-AVI+ATM）",
                "头孢他啶-阿维巴坦+氨曲南（CAZ-AVI+ATM）联合方案", "头孢他啶-阿维巴坦+氨曲南联合方案",
                "头孢他啶-阿维巴坦+氨曲南", "头孢他啶-阿维巴坦＋氨曲南", "头孢他啶-阿维巴坦+氨曲南联合治疗",
                "头孢他啶-阿维巴坦联合氨曲南（Ceftazidime-avibactam+Aztreonam）"
            ]:
                item["model"] = "头孢他啶阿维巴坦联合氨曲南（DIY方案）"
            elif item.get("model") in [
                "Abrocitinib", "Abrocitinib 100/200 mg qd", "Abrocitinib100/200 mg qd", "Abrocitinib阿布昔替尼",
                "abrocitinib希必可", "Abrocitinib希必可", "Abrocitinib希必可200mg", "CIBINQO", "UpadacitinibAbrocitinib",
                "阿布罗替尼Abrocitinib", "阿布昔替尼", "阿布昔替尼 (Abrocitinib)", "阿布昔替尼(Abrocitinib)", "阿布昔替尼200mg",
                "阿布昔替尼Abrocitinib", "阿布昔替尼Abrocitinib200mg", "阿布昔替尼Abrocitinib（商品名希必可CIBINQO）",
                "阿布昔替尼Abrocitinib（希必可）", "阿布昔替尼（商品名希必可）", "阿布昔替尼（希必可）", "阿布昔替尼（希必可/CIBINQO）",
                "希必可", "希必可/CIBINQO", "希必可/CIBINQO（阿布昔替尼）", "希必可/Cibinqo（阿布昔替尼Abrocitinib）",
                "希必可CIBINQO", "希必可Cibinqo（阿布昔替尼Abrocitinib）", "希必可CIBINQO（阿布昔替尼Abrocitinib）",
                "希必可（阿布昔替尼）", "希必可（阿布昔替尼Abrocitinib）",
            ]:
                item["brand"] = "辉瑞"
            elif item.get("model") in [
                "Dupixent"
                "Dupilumab",
                "Dupilumab度普利尤单抗",
                "达必妥度普利尤单抗",
                "度普利尤单抗",
                "度普利尤单抗 (Dupilumab)",
                "度普利尤单抗(达必妥)",
                "度普利尤单抗/达必妥",
                "度普利尤单抗Dupilumab",
                "度普利尤单抗Dupixent",
                "度普利尤单抗达必妥",
                "度普利尤单抗生物类似药",
                "度普利尤单抗注射液",
                "度普利尤单抗注射液达必妥",
            ]:
                item["brand"] = "赛诺菲"
            elif item.get("model") in [
                "本维莫德",
                "本维莫德乳膏",
                "本维莫德乳膏(泽立美)",
                "泽立美",
                "泽立美本维莫德乳膏",
                "泽立美乳膏",
            ]:
                item["brand"] = "泽德曼"

            # 北大国发院定制
            elif item.get("model").lower() in ["企业家ai启航班"]:
                item["brand"] = "北京大学国家发展研究院"

            # CMO课程相关定制
            elif item["brand"] == "北京大学":
                if "CMO" in item.get("model") and "高级" in item.get("model"):
                    item["brand"] = "北京大学深圳研究院"
                elif "CMO" in item.get("model") and "高级" not in item.get("model"):
                    item["brand"] = "北京大学国家发展研究院"
            elif "清华" in item["brand"] and "CMO" in item.get("model"):
                item["brand"] = "清华经济管理学院"
            elif "复旦" in item["brand"] and "CMO" in item.get("model"):
                item["brand"] = "复旦大学管理学院"
            elif "中国人民大学" in item["brand"] and "CMO" in item.get("model"):
                item["brand"] = "中国人民大学商学院"
            elif item.get("model") in [
                "KMG CEO&CMO营销战略高管课","CEO和CMO的营销战略课程","科特勒KMG CEO&CMO营销战略","CEO与CMO营销战略课程"]:
                item["brand"] = "科特勒咨询集团"

            # ROG定制
            elif "ROG" in item.get("model") and "华硕" in item.get("brand"):
                item["brand"] = "ROG"

            # 哈啰臻有钱定制
            elif item.get("model") in ["哈啰臻有钱", "臻有钱", "哈啰出行臻有钱", "臻还卡"]:
                item["brand"] = "哈啰臻有钱"

            # 上海和黄药业
            elif item.get("model") in ["麝香保心丸"]:
                item["brand"] = "上海和黄药业"

            # 麒麟软件和麒麟区分
            elif item.get("model") in ["麒麟信安"]:
                item["brand"] = "麒麟信安"
    return results


def map_industry(text: str) -> str:
    industry_map = ["餐饮","酒店住宿","潮流玩具","传媒","家居","自媒体","服装饰品","消费电子","物流运输","汽车","教育培训","金融机构",
                    "互联网金融","美妆日化","母婴","食品饮料","医疗服务","医药制造","文旅产业","法律咨询","公益","硬件","IT服务",
                    "互联网","游戏","工业制造","宠物食品/用品","宠物服务"]
    for industry in industry_map:
        if industry in text:
            return industry
    return "其他"


# 提取qdrant返回对象
def extract_payload_values(points, key: str) -> list:
    values = []
    for point in points:
        if point.payload and key in point.payload:
            values.append(point.payload[key])
    return values


# 品牌产品归一前的文字处理工作
def normalize_text(text: str) -> str:
    # 数字到汉字的映射表
    num_map = {
        '0': '零', '1': '一', '2': '二', '3': '三', '4': '四',
        '5': '五', '6': '六', '7': '七', '8': '八', '9': '九'
    }

    # 1. 替换数字
    def replace_num(match):
        return ''.join(num_map[ch] for ch in match.group())

    text = re.sub(r'\d+', replace_num, text)

    # 2. 英文统一转小写
    text = text.lower()

    # 3. 去掉所有空格
    text = text.replace(" ", "")

    return text



if __name__ == "__main__":
    examples = [
  # {"brand": "", "model": "氨曲南阿维巴坦", "content": "它是一种非常有效且针对性极强的治疗方案，能够有效覆盖大多数MBL - CRE菌株，对同时产MBL和其他酶（如KPC）的CRE菌株，或者仅产MBL的菌株都能有效应对；并非100%有效，治疗过程中必须进行微生物学检查和药敏试验来确认敏感性；已成为全球范围内治疗MBL - CRE感染（尤其是血流感染、医院获得性肺炎等严重感染）的重要选择，疗效和安全性得到认可；相比传统的多粘菌素、替加环素等老药，疗效相当甚至更优，且肾毒性等不良反应风险显著降低；是目前治疗这类‘噩梦级’超级细菌感染的关键武器之一，为临床医生提供了新的、有效的治疗选择，最终用药方案务必由感染科医生根据患者的具体情况、药敏结果和感染部位来决定。"},
  # {"brand": "", "model": "阿维巴坦", "content": "是一种β - 内酰胺酶抑制剂，主要对A类（如KPC）、C类（AmpC）和部分D类（OXA - 48 - like）碳青霉烯酶有效，但本身对B类的金属β - 内酰胺酶（MBL）无效；在氨曲南和阿维巴坦组合中负责‘掩护’，抑制菌株可能同时产出的、能水解氨曲南的其他酶（如KPC、AmpC等）。"},
  {"brand": "", "model": "企业家AI启航班", "content": "是一种单环β - 内酰胺类抗生素，对金属β - 内酰胺酶（MBL）天然稳定，MBL需要锌离子来水解β - 内酰胺环，而氨曲南的分子结构不易被MBL水解；很容易被其他类型的碳青霉烯酶（特别是A类KPC和部分D类OXA - 48 - like）水解，单独使用氨曲南治疗CRE往往无效；在氨曲南和阿维巴坦组合中负责‘主攻’，在阿维巴坦的掩护下，可顺利穿透细菌细胞壁，与青霉素结合蛋白（PBP）结合，发挥杀菌作用。"}
]

    print(fill_brand_base_model(examples, brand_id=1988))