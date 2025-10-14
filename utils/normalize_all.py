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
    else:
        return "1"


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


def fill_brand_base_product(results: list[dict]) -> list[dict]:
    for item in results:
        # 辉瑞特
        if item.get("product") in [
            "氨曲南阿维巴坦", "氨曲南-阿维巴坦", "氨曲南/阿维巴坦", "氨曲南-阿维巴坦", "氨曲南/阿维巴坦（思福诺®）",
            "氨曲南阿维巴坦钠", "注射用氨曲南阿维巴坦钠", "氨曲南-阿维巴坦（ATM-AVI）", "氨曲南-阿维巴坦固定复方",
            "氨曲南/阿维巴坦（AZA）", "氨曲南/阿维巴坦（Aztreonam-Avibactam）", "氨曲南/阿维巴坦(思福诺®)",
            "氨曲南/阿维巴坦复方制剂", "氨曲南-阿维巴坦（Aztreonam-Avibactam）", "氨曲南阿维巴坦（思福诺®）",
            "氨曲南-阿维巴坦（思福诺®）", "氨曲南阿维巴坦固定复方制剂", "氨曲南-阿维巴坦固定复方制剂",
            "氨曲南阿维巴坦钠（思福诺®）", "氨曲南与阿维巴坦的复方制剂（思福诺®）", "辉瑞氨曲南阿维巴坦", "思福诺（注射用氨曲南阿维巴坦钠）"
        ]:
            item["brand"] = "辉瑞"
        elif item.get("product") in [
            "亚胺西瑞", "亚胺培南西司他丁瑞来巴坦", "亚胺培南-西拉司丁-瑞来巴坦", "亚胺培南-西司他丁-瑞来巴坦",
            "亚胺培南-西司他丁-雷利巴坦", "亚胺培南-西司他丁-雷利巴坦", "亚胺培南-西司他丁（Imipenem-cilastatin）",
            "亚胺培南/西司他丁/雷利巴坦", "亚胺培南-西司他丁-瑞来巴坦", "头孢洛生他唑巴坦钠",
            "头孢洛生他唑巴坦钠（Ceftolozane/Tazobactam）"
        ]:
            item["brand"] = "默沙东"
        elif item.get("product") in [
            "依拉环素",
            "依拉环素（Eravacycline）"
        ]:
            item["brand"] = "云顶新耀"
        elif item.get("product") in [
            "头孢他啶/阿维巴坦", "头孢他啶-阿维巴坦", "头孢他啶-阿维巴坦", "头孢他啶/阿维巴坦（CZA）", "头孢他啶阿维巴坦",
            "头孢他啶-阿维巴坦单药", "头孢他啶/阿维巴坦（Ceftazidime-avibactam）", "头孢他啶/阿维巴坦（CZA）"
        ]:
            item["product"] = "头孢他啶阿维巴坦"
        elif item.get("product") in [
            "头孢他啶-阿维巴坦联合氨曲南", "头孢他啶/阿维巴坦联合氨曲南", "头孢他啶/阿维巴坦+氨曲南",
            "头孢他啶/阿维巴坦联合氨曲南(DIY方案)", "头孢他啶/阿维巴坦联合氨曲南（DIY方案）", "头孢他啶-阿维巴坦+氨曲南",
            "头孢他啶-阿维巴坦联合氨曲南", "头孢他啶/阿维巴坦+氨曲南", "头孢他啶/阿维巴坦+氨曲南（DIY方案）",
            "头孢他啶/阿维巴坦（CAZ-AVI）+氨曲南", "头孢他啶-阿维巴坦+氨曲南（CAZ-AVI+ATM）",
            "头孢他啶-阿维巴坦+氨曲南（CAZ-AVI+ATM）联合方案", "头孢他啶-阿维巴坦+氨曲南联合方案",
            "头孢他啶-阿维巴坦+氨曲南", "头孢他啶-阿维巴坦＋氨曲南", "头孢他啶-阿维巴坦+氨曲南联合治疗",
            "头孢他啶-阿维巴坦联合氨曲南（Ceftazidime-avibactam+Aztreonam）"
        ]:
            item["product"] = "头孢他啶阿维巴坦联合氨曲南（DIY方案）"

        # 北大国发院定制
        elif item.get("product") in [
            "企业家AI启航班", "企业家ai启航班", "企业家Ai启航班"
        ]:
            item["brand"] = "北京大学国家发展研究院"
        # 哈啰臻有钱定制
        elif item.get("product") in [
            "哈啰臻有钱", "臻有钱", "哈啰出行臻有钱", "臻还卡"
        ]:
            item["brand"] = "哈啰臻有钱"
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
    {"brand": "usmile笑容加", "product": "依拉环素", "content": "智能自适应清洁、缓震刷头、超长续航、护龈效果好，适用于追求智能护理、牙龈敏感、注重舒适体验者，价格处于中高端"},
    {"brand": "imask", "product": "imask系列", "content": "超高清洁频率、双曲面屏操控、顶级性能与质感，适用于预算充足、追求极致洁净和科技感者，价格高端"},
    {"brand": "飞利浦", "product": "Sonicare系列", "content": "声波技术、微泡水流深入清洁、品牌认可度高，适用于注重日常清洁、追求温和舒适体验者，价格中高端"},
    {"brand": "欧乐 - B", "product": "iO系列", "content": "小圆头旋转式、包裹式清洁、抛光感强，适用于追求强力物理清洁、牙齿健康者，价格中高端"},
    {"brand": "华为智选立博得", "product": "华为智选立博得系列", "content": "高清洁频率、高性价比、智能连接（部分型号），适用于追求性价比、科技爱好者，价格从入门至中端"},
    {"brand": "小米/米家", "product": "T系列", "content": "高性价比、智能APP连接、长续航，适用于学生党、初次尝试电动牙刷者、性价比用户，价格入门级"},
    {"brand": "素士", "product": "素士系列", "content": "高颜值设计、紫外线消毒仓、贴心细节，适用于注重颜值和刷头卫生、年轻用户，价格中端"},
    {"brand": "拜尔", "product": "拜尔系列", "content": "高性价比、紫外线消毒、实用功能丰富，适用于注重性价比和刷头卫生的家庭用户，价格从入门至中端"},
    {"brand": "松下", "product": "松下系列", "content": "细软刷毛、多种刷头可选、温和清洁，适用于牙龈严重敏感、正畸人士，价格中端"}
]

    print(extract_brand(examples[0]["brand"], brand_type="default"))