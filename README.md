# Image Library Management & Retrieval System

这是一个基于 **Streamlit** 和 **PyTorch** 开发的图像库管理与检索系统。它采用了经典的“模型-仓库-服务”（Model-Repository-Service）架构，逻辑分层清晰。

## 项目模块实现详解

### 1. 核心应用与界面层 (UI & Entry Point)
*   **`app/main.py`**: 应用程序入口。使用 **Streamlit** 构建多页面 Web 界面，负责页面路由（上传、图库、搜索、对比）以及全局状态（如数据库初始化、配置加载）的管理。
*   **`app/views/`**: 包含各个功能页面的具体实现：
    *   `upload.py`: 处理用户上传，集成文件验证。
    *   `library.py`: 提供图库浏览、分页显示和元数据查看功能。
    *   `search.py`: 相似度检索界面，允许用户选择模型和调整相似度阈值。
    *   `compare.py`: 实现图像的侧向对比，展示检索精度。

### 2. 机器学习与特征提取 (CV & ML)
这是项目的核心技术模块，负责将图像“向量化”：
*   **`app/models/model_manager.py`**: 模型管理中心。
    *   **架构支持**: 支持 **ViT (Vision Transformer)**、**ResNet-50** 和 **OSNet**（用于行人/物体再识别）。
    *   **推理引擎**: 使用 **PyTorch** 加载预训练模型，并自动适配 **GPU/CUDA** 加速。
    *   **特征提取**: 移除模型的分类头（Classification Head），提取倒数第二层的特征向量，并进行 **L2 归一化**，以便后续直接使用点积计算余弦相似度。
*   **`app/services/similarity_service.py`**:
    *   **检索算法**: 实现基于余弦相似度的检索。由于特征已归一化，检索过程简化为特征矩阵与查询向量的**点积运算**，效率极高。
    *   **批处理**: 支持全库图像特征的预计算（Precomputation），避免重复推理。

### 3. 业务逻辑服务层 (Services)
*   **`app/services/image_service.py`**: 处理图像的全生命周期：
    *   **上传处理**: 使用 **Pillow** 验证图像完整性、调整大小、生成缩略图。
    *   **文件存储**: 将原图和缩略图分别持久化到磁盘，并触发特征提取流程。
*   **`app/services/comparison_service.py`**: 专门用于多图对比逻辑，从检索历史中提取分数，组织对比视图所需的数据结构。

### 4. 数据持久化层 (Data & Storage)
*   **`app/models/entities.py` & `image_model.py`**:
    *   定义了严谨的 `ImageEntity` 实体，包含对 UUID、MIME 类型、图像尺寸等元数据的校验逻辑。
*   **`app/models/image_repository.py`**:
    *   使用 **SQLite** 存储图像元数据和特征向量（以 `BLOB` 格式存储二进制 embedding）。
    *   实现了复杂的 SQL 查询，包括分页、标签过滤和统计功能。
*   **`app/models/search_model.py`**: 记录每一次搜索的参数（模型、耗时、阈值）及结果，用于后续性能分析和搜索历史追踪。

### 5. 辅助与支撑模块 (Utils)
*   **`app/utils/config.py`**: 基于 YAML 的配置管理，控制模型路径、存储位置和系统阈值。
*   **`app/utils/logging.py`**: 结构化日志系统，包含性能监控装饰器（`@log_performance`），用于追踪模型推理和数据库查询的耗时。

## 技术栈
*   **Frontend**: Streamlit
*   **Deep Learning**: PyTorch, Torchvision
*   **Image Processing**: Pillow, OpenCV
*   **Database**: SQLite
*   **Numerical Computing**: NumPy, Scikit-learn

## 快速开始

1. **安装依赖**:
   ```bash
   pip install -r requirements.txt
   ```

2. **初始化数据库**:
   ```bash
   python scripts/init_db.py
   ```

3. **运行应用**:
   ```bash
   streamlit run app/main.py
   ```
