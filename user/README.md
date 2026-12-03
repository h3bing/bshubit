# user/ —— 用户数据根目录

每个用户在 user/ 下拥有一个独立子目录，目录名即用户标识 uid。所有与该用户相关的配置、会话、项目与记忆都收在这一个子目录里，互不干扰。

## 目录布局

user/
  <uid>/                   用户标识，只允许字母、数字、下划线、短横线
    profile.json           用户档案：账号、模型、主题、偏好选项
    sessions/              会话
      index.json           会话索引（id、标题、时间、轮数）
      <session-id>.json    单个会话正文（messages 数组）
    memory/                记忆条目
      notes.json           preference、project、rule、knowledge 四类
    projects/              用户的项目工作区
      <项目名>/

## profile.json 字段

uid                          用户标识，与目录名一致
display_name                 展示用名称
created_at                   创建日期
account                      登录账号
workspace                    该用户项目根目录的相对路径
model.name                   当前模型名
model.endpoint               模型接口地址
model.temperature            温度，整数 0 到 100
model.stream                 是否流式，取 0 或 1
theme                        主题文档路径
options.remember_credentials 是否记住凭据，取 0 或 1
options.max_turns            单会话最大轮数
options.max_tokens           单次请求最大 token

## 约定

1. 目录名即身份：user/<uid>/ 的 uid 是该用户唯一的键，客户端不跨目录读取他人数据。
2. 缺失即默认：profile.json 不存在时客户端按默认值创建；sessions/index.json、memory/notes.json 不存在时按空列表处理，页面显示空态而不是报错。
3. 不写敏感明文：profile.json 只存模型名、地址、温度等非敏感配置；API Key 等凭据不入档，由运行期参数或环境变量注入。
4. 目录名校验：客户端只接受由字母、数字、下划线、短横线组成的 uid，长度 1 到 32，拒绝双点、斜杠、空格等可能造成路径穿越的输入。

## 已有用户

default   默认用户，模型 DeepSeek-V4-Pro，温度 30，流式开启
demo      演示用户，模型 LongCat-2.5，温度 60，流式关闭
