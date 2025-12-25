"""
Main Streamlit application for Image Library Management and Retrieval.

This is the entry point for the image retrieval application that provides
a web interface for uploading, searching, and comparing images.
"""

import streamlit as st
import sys
from pathlib import Path

# Add app directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from utils.config import get_config
from utils.logging import get_logger, setup_logging
from utils.database import get_db_manager, initialize_database

# Page imports
from views.upload import show_upload_page
from views.library import show_library_page
from views.search import show_search_page
from views.compare import show_comparison_page


# Initialize logging
logger = get_logger(__name__)


def main():
    """Main application entry point."""
    try:
        st.set_page_config(
            page_title="Image Library & Retrieval",
            page_icon="🖼️",
            layout="wide",
            initial_sidebar_state="expanded"
        )
        
        # Initialize configuration
        config = get_config()

        # Setup logging
        setup_logging(level="INFO", log_file="logs/app.log", json_format=True)
        logger.info("Starting Image Library Management and Retrieval Application")

        # Initialize database
        try:
            initialize_database()
            db_manager = get_db_manager()
            logger.info("Database initialized successfully")
        except Exception as e:
            logger.error(f"Database initialization failed: {e}")
            st.error("Failed to initialize database. Please check logs for details.")
            return

        # Custom CSS for better styling
        st.markdown("""
        <style>
        .main-header {
            font-size: 2.5rem;
            font-weight: bold;
            text-align: center;
            color: #1f77b4;
            margin-bottom: 2rem;
        }
        .page-header {
            font-size: 1.8rem;
            font-weight: 600;
            color: #333;
            margin-bottom: 1rem;
            padding-bottom: 0.5rem;
            border-bottom: 2px solid #e0e0e0;
        }
        .metric-container {
            background: #f0f2f6;
            padding: 1rem;
            border-radius: 0.5rem;
            margin: 0.5rem 0;
        }
        </style>
        """, unsafe_allow_html=True)

        # --- Sidebar ---
        with st.sidebar:
            st.title("🖼️ Image Retrieval")

            # Page selection
            page_options = {
                "Upload": "📤 Upload Images",
                "Library": "📚 Image Library",
                "Search": "🔍 Similarity Search",
                "Compare": "⚖️ Visual Comparison"
            }
            page_selection = st.radio(
                "Navigation",
                options=list(page_options.keys()),
                format_func=lambda key: page_options[key]
            )

            st.markdown("---")

            # System Status
            st.header("📊 System Status")
            try:
                storage_info = db_manager.get_storage_info()
                st.metric("Total Images", storage_info.get('total_images', 0))
                st.metric("Storage Used", f"{storage_info.get('storage_used_mb', 0):.1f} MB")

                available_models = config.get_all_models()
                st.metric("Available Models", len(available_models))

                st.write("**Models:** " + ", ".join(available_models))
            except Exception as e:
                st.error("Failed to load status.")
                logger.error(f"System status error: {e}")

            st.markdown("---")

            # Configuration Info
            st.header("⚙️ Configuration")
            st.info(f"""
            **Default Model:** {config.default_model}
            **Max Image Size:** {config.max_image_size_mb}MB
            **GPU Acceleration:** {'✅ Enabled' if config.cuda_available else '❌ Disabled'}
            """)

        # --- Main Page Content ---
        st.markdown(f'<div class="main-header">{page_options[page_selection]}</div>', unsafe_allow_html=True)
        st.markdown("---")

        # Page routing
        page_functions = {
            "Upload": show_upload_page,
            "Library": show_library_page,
            "Search": show_search_page,
            "Compare": show_comparison_page
        }

        # Execute selected page function
        if page_selection in page_functions:
            page_functions[page_selection]()
        else:
            st.error("Page not found!")
            logger.error(f"Invalid page selection: {page_selection}")

        # Footer
        st.markdown("---")
        st.markdown("""
        <div style='text-align: center; color: #666; font-size: 0.9rem;'>
        Image Library Management & Retrieval v0.1.0 | Built with Streamlit & PyTorch
        </div>
        """, unsafe_allow_html=True)

    except Exception as e:
        logger.error(f"Application startup failed: {e}", exc_info=True)
        st.error(f"Application failed to start: {e}")
        st.error("Please check the application logs for more details.")


if __name__ == "__main__":
    main()