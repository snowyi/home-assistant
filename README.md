# Snowyi

适用于 Home Assistant 2026.4.0 及以上版本的 Snowyi 局域网集成。需要支持 Snowyi Open API 的主机。可用设备与控制功能取决于主机配置和配对授权。

## 安装与配对

1. 将仓库中的 custom_components/snowyi 文件夹复制到 Home Assistant 配置目录下的 custom_components/ 中。
2. 如果主机使用自签名证书，将已核实的主机公钥证书保存为配置目录下的 snowyi.pem。
3. 重启 Home Assistant，在「设置 → 设备与服务 → 添加集成」中搜索 Snowyi。
4. 按提示输入主机 HTTPS 地址和一次性配对码。
