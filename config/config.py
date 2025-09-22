# config.py
# 生产环境doris配置
PRODUCT_DORIS_CONFIG = {
    "host": "192.168.67.140",
    "port": 9030,
    "user": "bfd_bmf_test",
    "password": "bfd_ibg_mf@168",
    "database": "bfd_geo_data_v1"
}

#测试环境doris配置
TEST_DORIS_CONFIG = {
    "host": "192.168.67.140",
    "port": 9030,
    "user": "bfd_bmf_test",
    "password": "bfd_ibg_mf@168",
    "database": "bfd_geo_data_v1"
}

QDRANT_CONFIG = {
    "url": "192.168.67.131:6333",
    "api_key": None,
    "prefer_grpc": False,
    "timeout": 30
}