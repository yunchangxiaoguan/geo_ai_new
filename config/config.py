# ------------ Doris ------------
# 生产环境doris配置
# DORIS_CONFIG = {
#     "host": "192.168.67.140",
#     "port": 9030,
#     "user": "bfd_bmf_test",
#     "password": "bfd_ibg_mf@168",
#     "database": "bfd_geo_data_v1"
# }

#测试环境doris配置
# DORIS_CONFIG = {
#     "host": "192.168.67.140",
#     "port": 9030,
#     "user": "data_product",
#     "password": "data_product@create",
#     "database": "mf_data_product_test"
# }

DORIS_CONFIG = {
    "host": "192.168.67.140",
    "port": 9030,
    "user": "bfd_bmf_test",
    "password": "bfd_ibg_mf@168",
    "database": "mf_data_product_test"
}


# ------------- Qdrant -----------------
# 生产环境qdrant配置
# QDRANT_CONFIG = {
#     "host": "192.168.67.191",
#     "port": 6333,
#     "brand_collection": "geo_brand_aliases",
#     "product_collection": "geo_product_aliases"
# }

# 测试环境qdrant配置
QDRANT_CONFIG = {
    "host": "192.168.67.131",
    "port": 6333,
    "brand_collection": "geo_brand_aliases_master",
    "product_collection": "geo_product_aliases_master",
}