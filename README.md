# wxpusher Receiver
> Home Assistant自定义组件，用于在HA中接收wxpusher订阅消息

## 安装方法一
### 使用HACS安装（推荐）
1. 确保您的Home Assistant已安装[HACS](https://hacs.xyz/)
2. 在HACS中添加此仓库作为自定义仓库：[![Add Repository to HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=longnk&repository=ha-wxpusher-receiver&category=integration)
   - 进入HACS > 集成
   - 点击右上角的三个点，选择"自定义仓库"
   - 添加URL `https://github.com/longnk/ha-wxpusher-receiver`，类别选择"Integration"
3. 在HACS中搜索"wxpusher Receiver"并安装
4. 重启Home Assistant

### 手动安装
1. 下载最新代码
2. 解压并将`custom_components/wxpusher_receiver`目录复制到您Home Assistant的`custom_components`目录中
3. 重启Home Assistant

## 配置方法
1. 进入配置 > 集成
2. 点击"+"按钮添加新集成
3. 搜索"wxpusher Receiver"并选择
4. 打开已注册wxpusher的微信帐号扫码后完成绑定
