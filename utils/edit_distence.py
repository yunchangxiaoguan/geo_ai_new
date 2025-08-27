# 暂未启用，有些逻辑还有问题

def edit_distance(s1: str, s2: str) -> int:
    """
    计算两个字符串的编辑距离（Levenshtein Distance）
    编辑操作包括：插入、删除、替换，每个操作代价为1
    """
    m, n = len(s1), len(s2)
    dp = [[0] * (n + 1) for _ in range(m + 1)]

    # 初始化边界
    for i in range(m + 1):
        dp[i][0] = i
    for j in range(n + 1):
        dp[0][j] = j

    # 动态规划填表
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if s1[i - 1] == s2[j - 1]:
                cost = 0
            else:
                cost = 1
            dp[i][j] = min(
                dp[i - 1][j] + 1,      # 删除
                dp[i][j - 1] + 1,      # 插入
                dp[i - 1][j - 1] + cost  # 替换
            )
    return dp[m][n]


s1 = "西安大麦"
s2 = "北京大麦"

dist = edit_distance(s1, s2)
similarity = 1 - dist / max(len(s1), len(s2))  # 归一化相似度（0~1之间）

print(f"编辑距离: {dist}")
print(f"相似度: {similarity:.2f}")