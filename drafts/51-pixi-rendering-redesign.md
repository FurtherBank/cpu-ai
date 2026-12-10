# 51 游戏渲染体系重构设计

## 目标

将当前“旧 Canvas 绘制结果再贴到 Pixi”改为职责清晰的渲染体系，满足以下验收条件：

- 地图、英雄、怪物、道具、门、特效和界面元素拥有稳定的层级与坐标语义。
- 大地图在视口内正确裁剪，13×13 等大于视口的楼层不会溢出到状态栏或黑边区域。
- 英雄以资源帧的真实尺寸绘制在对应格子内，位置和朝向由游戏状态决定。
- Canvas 的 CSS 尺寸始终等于屏幕上的布局尺寸，内部缓冲区按设备像素比率创建。
- DPR 1、DPR 2 和窗口缩放时都保持清晰的像素边缘与正确比例。
- Solid 负责状态驱动的界面，Pixi 负责世界场景。两者不重复绘制同一内容。
- 旧 Canvas 不再作为最终可见画面，也不再参与坐标计算。

## 当前系统的根因

当前实现同时存在四种尺寸：

- 游戏逻辑尺寸，例如单格 32 像素和 11×11 视口。
- 楼层内容尺寸，例如 MT1 的 13×13 地图。
- 旧引擎通过 CSS scale 得到的屏幕尺寸。
- Pixi renderer 和浏览器 Canvas 的内部像素尺寸。

SurfaceSync 把旧 Canvas 当成纹理后，无法知道 Canvas 内部已经应用过哪些摄像机偏移、裁剪、HD ratio 和 CSS transform。因此出现了以下连锁问题：

text
楼层内容尺寸
→ 旧 Canvas 摄像机偏移
→ gameDraw CSS scale
→ Pixi Sprite 再缩放
→ 浏览器 DPR 再缩放
→ 地图、英雄和状态栏进入不同坐标系

当前截图中的错位、英雄尺寸异常、地图溢出和大屏模糊都来自这条链路。

## 渲染内容的完整分类

### 页面布局层

由 Solid 和普通 DOM 负责：

- 游戏外框和响应式布局。
- 启动页、资源加载提示和失败提示。
- 状态栏结构、按钮、工具栏。
- 存档、怪物手册、楼层选择、商店、确认框和文本输入框。
- 无障碍语义、焦点管理和键盘操作。

页面布局层只负责布局和交互，不绘制地图内容。

### Pixi 世界层

由 Pixi 负责：

- 地板、墙、门、楼梯和装饰地形。
- 怪物、NPC、道具和事件图块。
- 英雄与英雄动画帧。
- 伤害数字和战斗提示。
- 地图内的天气、全局动画和临时特效。
- 地图内的遮罩、黑幕和过渡效果。

世界层只在一个 Pixi Application 中渲染，不再创建多个旧 Canvas 作为最终图层。

### Pixi UI 层

只有确实需要像素画布表现的内容才进入 Pixi：

- 地图内的像素字体数字。
- 地图内的特殊滤镜和过渡。
- 需要与世界坐标绑定的提示。

状态栏、菜单、对话框和按钮优先由 Solid DOM 实现。

## 坐标模型

### 逻辑世界坐标

- 单格大小固定为 32。
- 楼层坐标使用 gridX/gridY。
- 世界像素坐标为 gridX * 32/gridY * 32。
- 英雄、怪物和道具的原点规则统一为“格子左上角”。

### 游戏视口坐标

- 当前视口默认是 11×11 格，即 352×352 逻辑像素。
- 大于视口的楼层通过 camera offset 显示。
- 视口使用 Pixi mask 裁剪，任何世界 Sprite 都不能直接越过视口边界。
- camera offset 由一个对象统一提供，不允许各绘制函数自行读取 DOM left/top。

### 布局坐标

- 游戏视口在布局中的位置由 Solid 的 layout store 提供。
- Pixi worldViewport 只接收一个布局矩形和一个缩放值。
- 状态栏、工具栏和游戏视口的布局矩形来自同一份测量结果。

### 设备像素坐标

- Pixi Canvas 的 CSS 宽高等于布局矩形的屏幕尺寸。
- Pixi Application 使用 resolution=devicePixelRatio 和 autoDensity=true。
- Sprite 的逻辑坐标不乘 DPR。
- 像素风格通过 nearest scaling 和整数屏幕坐标保持清晰。

## 场景树

text
Application.stage
├── layoutBackground
├── worldViewport
│   ├── worldBackground
│   ├── worldTiles
│   ├── worldObjects
│   ├── worldActors
│   ├── worldEffects
│   └── worldCurtain
├── pixelUi
└── debugOverlay

- worldViewport 持有位置、缩放和 mask。
- worldTiles 只在换层或地图状态变化时重建。
- worldObjects 负责门、道具、NPC、怪物等静态或半静态对象。
- worldActors 负责英雄和移动对象。
- worldEffects 负责短生命周期动画。
- debugOverlay 默认关闭，不进入用户画面。

## 状态驱动接口

定义一个只读的渲染状态：

text
interface RenderState {
  layout: {
    viewport: { x: number; y: number; width: number; height: number };
    scale: number;
  };
  camera: {
    offsetX: number;
    offsetY: number;
  };
  floor: {
    id: string;
    width: number;
    height: number;
    blocks: RenderBlock[];
  };
  hero: RenderActor | null;
  actors: RenderActor[];
  effects: RenderEffect[];
  curtain: { color: string; alpha: number } | null;
}

游戏逻辑继续维护自己的状态。渲染层只通过 selector 将游戏状态转换为 RenderState，不直接读写 gameStatus 的嵌套字段，也不依赖 DOM 样式反推游戏坐标。

## 资源管理

- 使用 Pixi Assets 统一加载图片和 spritesheet。
- 每种素材建立明确的纹理来源和 frame 规则。
- 英雄、怪物、道具和地形使用同一套 frame 解析器。
- 资源加载完成前显示 Solid 加载态。
- 资源失败进入可见错误态，不能让场景停在黑屏。

## 更新策略

- 楼层变化时重建 tile 和对象容器。
- 英雄位置、朝向、动画帧变化时只更新英雄 Sprite。
- 单个对象变化时按稳定 ID 更新对应 Sprite。
- 特效使用生命周期列表，到期后销毁。
- resize 只更新 layout、worldViewport 和 renderer，不重建资源纹理。
- 不使用每帧清空并重贴整张 Canvas 的同步方式。

## 迁移顺序

- 冻结现有工作树，保留当前截图、MT1 状态和尺寸探针。
- 恢复 Pixi 迁移前的可运行基线，移除当前 SurfaceSync 和错误的根场景 mask。
- 建立 Pixi Application、layout store、worldViewport 和 DPR 策略。
- 用 Pixi 原生 Sprite 重建 MT1 的地形、门、道具、怪物和英雄。
- 用 Solid 重建状态栏、工具栏、弹层和输入对话框。
- 接入动态特效、回放层、天气和过渡。
- 删除旧 Canvas 最终输出路径。
- 接入统一的 inspectRender 和尺寸验收探针。

## 每阶段停止条件

- 任一阶段出现新的坐标系或尺寸换算分支时停止扩展，先修正共享坐标模型。
- 真实截图出现内容溢出、重复绘制或状态栏遮挡时回退到上一阶段。
- 只有在 MT1 的 100%、150%、DPR 2 和窗口 resize 均通过后，才扩展到其他楼层。

## 验收探针

每次验收都记录：

- viewport 的 CSS 矩形。
- renderer 的逻辑尺寸、Canvas CSS 尺寸和 backing store 尺寸。
- devicePixelRatio。
- camera offset 和 worldViewport transform。
- hero Sprite 的格坐标、屏幕矩形和资源 frame。
- 场景树中每个容器的 children 数量。
- 是否存在旧 Canvas 可见节点。
- 是否存在重复的英雄、地图或状态栏绘制。

## 本次重构的明确取舍

- 不再保证旧 Canvas 绘制函数继续作为最终画面。
- 不再通过复制 Canvas 纹理维持旧绘制逻辑。
- 不再让 Pixi 读取 gameDraw.style.left/top 作为游戏世界坐标。
- 不再让状态栏同时由 DOM 和 Canvas 绘制。
- 允许删除当前 Pixi 迁移中已经证明会制造错位的桥接代码。

