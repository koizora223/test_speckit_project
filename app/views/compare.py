"""
Comparison page component for Image Library Management and Retrieval.

This page provides side-by-side visual comparison functionality allowing users
to compare query images with retrieved matches using independent controls.
"""

import sys
from pathlib import Path

# Add app directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
import time
from typing import List, Dict, Any, Optional
from PIL import Image as PILImage

from services.comparison_service import ComparisonService
from utils.config import get_config
from utils.logging import get_logger, handle_exceptions

# Create demo images directory if it doesn't exist
DEMO_IMAGES_DIR = Path("data/sample_images")
DEMO_IMAGES_DIR.mkdir(parents=True, exist_ok=True)

logger = get_logger(__name__)


def show_comparison_page():
    """Display the image comparison page."""
    try:
        st.header("⚖️ Image Comparison")
        st.write("Compare query images with search results side-by-side.")

        # Initialize services
        comparison_service = ComparisonService()
        config = get_config()

        # Check if comparison data is available in session state
        if 'comparison_data' not in st.session_state:
            st.info("📋 No comparison selected. You can:")
            col1, col2 = st.columns(2)

            with col1:
                if st.button("🔍 Search for Similar Images", help="Go to search page to find similar images"):
                    st.session_state.page = 'Search'
                    st.rerun()

            with col2:
                if st.button("🎭 Demo Comparison", help="View a demo comparison with sample data"):
                    _create_demo_comparison_data()
                    st.rerun()

            st.markdown("---")
            _show_comparison_instructions()
            return

        # Display comparison interface
        comparison_data = st.session_state.comparison_data
        _display_comparison_interface(comparison_data, comparison_service)

    except Exception as e:
        logger.error(f"Comparison page error: {e}")
        st.error(f"An error occurred: {e}")
        st.error("Please try again or check the application logs for details.")


def _show_comparison_instructions():
    """Show instructions for using the comparison feature."""
    st.subheader("📖 How to Use Comparison")

    with st.expander("🔍 Getting Started"):
        st.write("""
        **To use the image comparison feature:**

        1. **Perform a similarity search** on the Search page
        2. **Select images to compare** from the search results
        3. **Click 'Compare'** on any result image
        4. **View side-by-side comparison** with independent controls

        The comparison view shows:
        - Query image (left) vs Result images (right)
        - Similarity scores and ranking
        - Independent zoom and pan controls
        - Navigation between result sets
        """)

    with st.expander("⌨️ Keyboard Shortcuts"):
        st.write("""
        **Navigation Shortcuts:**
        - `← / →` - Navigate between result images
        - `+ / -` - Zoom in/out
        - `R` - Reset view
        - `ESC` - Exit comparison mode
        """)

    with st.expander("🎛️ Controls"):
        st.write("""
        **Available Controls:**
        - **Zoom slider** - Adjust zoom level for each image
        - **Pan controls** - Click and drag to move around
        - **Image navigation** - Browse through different result sets
        - **Side-by-side view** - Independent control for each image
        """)


def _display_comparison_interface(comparison_data: Dict[str, Any], comparison_service: ComparisonService):
    """Display the main comparison interface."""
    try:
        # Get comparison metadata
        query_image = comparison_data.get('query_image', {})
        result_images = comparison_data.get('result_images', [])
        comparison_timestamp = comparison_data.get('comparison_timestamp', '')

        if not result_images:
            st.warning("No result images to compare.")
            return

        # Display comparison header
        st.subheader("🔍 Comparison View")

        col1, col2, col3 = st.columns([1, 2, 1])

        with col1:
            if st.button("← Back to Search"):
                # Clear comparison data and go back to search
                if 'comparison_data' in st.session_state:
                    del st.session_state.comparison_data
                st.rerun()

        with col2:
            # Comparison info
            st.write(f"**Comparing {len(result_images)} images**")
            if comparison_timestamp:
                st.caption(f"Generated: {comparison_timestamp}")

        with col3:
            # Navigation controls
            _show_navigation_controls(comparison_data, result_images)

        st.markdown("---")

        # Display main comparison view
        _show_main_comparison_view(query_image, result_images, comparison_service)

        # Display comparison details
        _show_comparison_details(result_images)

    except Exception as e:
        logger.error(f"Comparison interface error: {e}")
        st.error(f"Failed to display comparison: {e}")


def _show_navigation_controls(comparison_data: Dict[str, Any], result_images: List[Dict[str, Any]]):
    """Show navigation controls for moving between different result sets."""
    try:
        st.write("**Navigation**")

        # Result set selector
        result_options = [
            f"Result {i+1}: {img.get('filename', 'Unknown')} ({img.get('similarity_score', 0):.3f})"
            for i, img in enumerate(result_images)
        ]

        if 'current_comparison_index' not in st.session_state:
            st.session_state.current_comparison_index = 0

        selected_result = st.selectbox(
            "Select result to focus:",
            options=result_options,
            index=st.session_state.current_comparison_index,
            key="comparison_result_selector"
        )

        if selected_result:
            # Update current comparison index
            st.session_state.current_comparison_index = result_options.index(selected_result)

        # Navigation arrows
        col1, col2 = st.columns(2)

        with col1:
            if st.button("← Previous", disabled=(st.session_state.current_comparison_index == 0)):
                st.session_state.current_comparison_index = max(0, st.session_state.current_comparison_index - 1)
                st.rerun()

        with col2:
            if st.button("Next →", disabled=(st.session_state.current_comparison_index == len(result_images) - 1)):
                st.session_state.current_comparison_index = min(len(result_images) - 1, st.session_state.current_comparison_index + 1)
                st.rerun()

    except Exception as e:
        logger.error(f"Navigation controls error: {e}")
        st.error(f"Failed to load navigation controls: {e}")


def _show_main_comparison_view(query_image: Dict[str, Any], result_images: List[Dict[str, Any]], comparison_service: ComparisonService):
    """Display the main side-by-side comparison view."""
    try:
        # Initialize zoom states if not present
        if 'query_image_zoom' not in st.session_state:
            st.session_state.query_image_zoom = 1.0
        if 'query_image_offset' not in st.session_state:
            st.session_state.query_image_offset = (0, 0)

        if 'result_image_zoom' not in st.session_state:
            st.session_state.result_image_zoom = 1.0
        if 'result_image_offset' not in st.session_state:
            st.session_state.result_image_offset = (0, 0)

        # Get current result to focus on
        current_index = st.session_state.get('current_comparison_index', 0)
        current_result = result_images[current_index]

        # Create two columns for side-by-side comparison
        col1, col2 = st.columns(2)

        # Query image column
        with col1:
            st.write("**🔍 Query Image**")
            _display_image_with_controls(
                image_data=query_image,
                zoom_key="query_image_zoom",
                offset_key="query_image_offset",
                image_type="query"
            )

        # Result image column
        with col2:
            st.write(f"**🎯 Result Image #{current_index + 1}**")
            _display_image_with_controls(
                image_data=current_result,
                zoom_key="result_image_zoom",
                offset_key="result_image_offset",
                image_type="result",
                show_similarity_score=True
            )

        # Reset controls
        if st.button("🔄 Reset View", help="Reset zoom and pan for both images"):
            st.session_state.query_image_zoom = 1.0
            st.session_state.query_image_offset = (0, 0)
            st.session_state.result_image_zoom = 1.0
            st.session_state.result_image_offset = (0, 0)
            st.rerun()

    except Exception as e:
        logger.error(f"Main comparison view error: {e}")
        st.error(f"Failed to display comparison view: {e}")


def _display_image_with_controls(image_data: Dict[str, Any], zoom_key: str, offset_key: str, image_type: str, show_similarity_score: bool = False):
    """Display an image with zoom and pan controls."""
    try:
        # Image metadata
        filename = image_data.get('filename', 'Unknown')
        filepath = image_data.get('filepath') or image_data.get('thumbnail_path')
        width = image_data.get('width', 0)
        height = image_data.get('height', 0)
        similarity_score = image_data.get('similarity_score')
        rank = image_data.get('rank')

        # Check if this is demo data and file doesn't exist
        is_demo = st.session_state.get('comparison_data', {}).get('is_demo', False)
        if not filepath or not Path(filepath).exists():
            if is_demo:
                # Show placeholder for demo data
                st.info(f"📷 {filename}")
                st.caption("Demo image placeholder")
                # Still show the metadata even without the actual image
                st.caption(f"**File:** {filename}")
                st.caption(f"**Dimensions:** {width}x{height} pixels")
                if show_similarity_score and similarity_score is not None:
                    # Show similarity score for demo
                    if similarity_score >= 0.9:
                        score_color = "🟢"
                        score_text = "Excellent"
                    elif similarity_score >= 0.8:
                        score_color = "🟡"
                        score_text = "Good"
                    elif similarity_score >= 0.7:
                        score_color = "🟠"
                        score_text = "Fair"
                    else:
                        score_color = "🔴"
                        score_text = "Low"
                    st.markdown(f"**{score_color} Similarity:** {similarity_score:.3f} ({score_text})")
                if rank is not None:
                    st.caption(f"**Rank:** #{rank}")
                return
            else:
                st.warning(f"Image not found: {filename}")
                return

        # For demo data, show a demo banner
        if is_demo:
            st.markdown("🧪 **Demo Data**", help="This is demonstration data for testing the comparison interface")

        # Zoom controls
        col1, col2 = st.columns([2, 1])

        with col1:
            zoom_value = st.slider(
                f"Zoom ({image_type})",
                min_value=0.1,
                max_value=5.0,
                value=st.session_state[zoom_key],
                step=0.1,
                key=f"zoom_slider_{zoom_key}"
            )
            st.session_state[zoom_key] = zoom_value

        with col2:
            if st.button(f"🔍+", help="Zoom in", key=f"zoom_in_{zoom_key}"):
                st.session_state[zoom_key] = min(5.0, st.session_state[zoom_key] + 0.2)
                st.rerun()

            if st.button(f"🔍-", help="Zoom out", key=f"zoom_out_{zoom_key}"):
                st.session_state[zoom_key] = max(0.1, st.session_state[zoom_key] - 0.2)
                st.rerun()

        # Pan controls
        col1, col2, col3 = st.columns(3)

        with col1:
            if st.button("⬅", help="Pan left", key=f"pan_left_{zoom_key}"):
                current_offset = st.session_state[offset_key]
                st.session_state[offset_key] = (current_offset[0] - 50, current_offset[1])
                st.rerun()

        with col2:
            if st.button("⬆", help="Pan up", key=f"pan_up_{zoom_key}"):
                current_offset = st.session_state[offset_key]
                st.session_state[offset_key] = (current_offset[0], current_offset[1] - 50)
                st.rerun()

        with col3:
            if st.button("⬇", help="Pan down", key=f"pan_down_{zoom_key}"):
                current_offset = st.session_state[offset_key]
                st.session_state[offset_key] = (current_offset[0], current_offset[1] + 50)
                st.rerun()

        # Display image with current zoom and offset
        try:
            # Calculate display size
            base_width = min(600, width) if width > 0 else 600
            display_width = int(base_width * st.session_state[zoom_key])

            # Display image
            st.image(
                filepath,
                caption=f"{filename} ({width}x{height})",
                use_column_width=True,
                width=display_width
            )

            # Display metadata
            st.caption(f"**File:** {filename}")
            st.caption(f"**Dimensions:** {width}x{height} pixels")

            if show_similarity_score and similarity_score is not None:
                # Color code similarity score
                if similarity_score >= 0.9:
                    score_color = "🟢"
                    score_text = "Excellent"
                elif similarity_score >= 0.8:
                    score_color = "🟡"
                    score_text = "Good"
                elif similarity_score >= 0.7:
                    score_color = "🟠"
                    score_text = "Fair"
                else:
                    score_color = "🔴"
                    score_text = "Low"

                st.markdown(f"**{score_color} Similarity:** {similarity_score:.3f} ({score_text})")

            if rank is not None:
                st.caption(f"**Rank:** #{rank}")

        except Exception as img_error:
            logger.error(f"Error displaying image {filename}: {img_error}")
            st.error(f"Failed to display image: {filename}")

    except Exception as e:
        logger.error(f"Image controls error: {e}")
        st.error(f"Failed to load image controls: {e}")


def _show_comparison_details(result_images: List[Dict[str, Any]]):
    """Show detailed comparison information."""
    st.markdown("---")
    st.subheader("📊 Comparison Details")

    # Create comparison table
    comparison_data = []
    for i, img in enumerate(result_images):
        comparison_data.append({
            "Rank": i + 1,
            "Filename": img.get('filename', 'Unknown'),
            "Similarity Score": f"{img.get('similarity_score', 0):.3f}",
            "Dimensions": f"{img.get('width', 0)}x{img.get('height', 0)}",
            "Quality": _get_similarity_quality(img.get('similarity_score', 0))
        })

    if comparison_data:
        st.table(comparison_data)

    # Export comparison data
    if st.button("📥 Export Comparison Data", help="Download comparison results as CSV"):
        _export_comparison_data(comparison_data)


def _get_similarity_quality(similarity_score: float) -> str:
    """Get quality description for similarity score."""
    if similarity_score >= 0.9:
        return "🟢 Excellent"
    elif similarity_score >= 0.8:
        return "🟡 Good"
    elif similarity_score >= 0.7:
        return "🟠 Fair"
    else:
        return "🔴 Low"


def _export_comparison_data(comparison_data: List[Dict[str, Any]]):
    """Export comparison data to CSV."""
    try:
        import csv
        from io import StringIO

        # Create CSV content
        output = StringIO()
        if comparison_data:
            fieldnames = comparison_data[0].keys()
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(comparison_data)

            # Create download button
            st.download_button(
                label="📥 Download CSV",
                data=output.getvalue(),
                file_name=f"comparison_results_{int(time.time())}.csv",
                mime="text/csv"
            )

    except Exception as e:
        logger.error(f"Export comparison data error: {e}")
        st.error(f"Failed to export comparison data: {e}")


def initiate_comparison(query_image_id: str, result_image_ids: List[str]):
    """
    Initialize comparison data for the given images.

    Args:
        query_image_id: ID of the query image
        result_image_ids: List of result image IDs to compare
    """
    try:
        comparison_service = ComparisonService()

        # Get comparison data
        comparison_data = comparison_service.get_comparison_data(
            query_image_id=query_image_id,
            result_ids=result_image_ids
        )

        # Store in session state
        st.session_state.comparison_data = comparison_data
        st.session_state.current_comparison_index = 0

        logger.info(f"Comparison initialized: query={query_image_id}, results={len(result_image_ids)}")

    except Exception as e:
        logger.error(f"Failed to initiate comparison: {e}")
        st.error(f"Failed to load comparison: {e}")


def _create_demo_images():
    """Create demo images for comparison functionality."""
    # Query image - a colorful abstract pattern
    query_image = PILImage.new('RGB', (800, 600), color='white')
    query_image.paste((100, 150, 200), (100, 100, 700, 500))  # Blue rectangle
    query_image.paste((200, 100, 100), (200, 200, 600, 400))  # Red rectangle
    query_image.save(DEMO_IMAGES_DIR / "demo_query.jpg", "JPEG")

    # Result 1 - Very similar (95% similarity)
    result1 = PILImage.new('RGB', (800, 600), color='white')
    result1.paste((110, 160, 210), (100, 100, 700, 500))  # Slightly different blue
    result1.paste((195, 95, 95), (200, 200, 600, 400))   # Slightly different red
    result1.save(DEMO_IMAGES_DIR / "demo_result_1.jpg", "JPEG")

    # Result 2 - Similar (87% similarity)
    result2 = PILImage.new('RGB', (800, 600), color='white')
    result2.paste((120, 170, 220), (100, 100, 700, 500))  # Different blue
    result2.paste((180, 90, 90), (220, 220, 580, 380))   # Different red, slightly offset
    result2.save(DEMO_IMAGES_DIR / "demo_result_2.jpg", "JPEG")

    # Result 3 - Moderately similar (79% similarity)
    result3 = PILImage.new('RGB', (800, 600), color='white')
    result3.paste((80, 120, 180), (120, 120, 680, 480))  # Different blue, offset
    result3.paste((150, 80, 80), (180, 180, 620, 420))  # Different red
    result3.save(DEMO_IMAGES_DIR / "demo_result_3.jpg", "JPEG")

    # Result 4 - Somewhat similar (73% similarity)
    result4 = PILImage.new('RGB', (800, 600), color='white')
    result4.paste((60, 100, 160), (80, 80, 720, 520))   # More different blue
    result4.paste((120, 60, 60), (150, 150, 650, 450))  # More different red
    result4.save(DEMO_IMAGES_DIR / "demo_result_4.jpg", "JPEG")


def _create_demo_comparison_data():
    """Create demo comparison data for testing and demonstration."""
    # Create demo images if they don't exist
    if not (DEMO_IMAGES_DIR / "demo_query.jpg").exists():
        _create_demo_images()

    # Create demo query image data
    demo_query_image = {
        'id': 'demo_query_001',
        'filename': 'demo_query_image.jpg',
        'filepath': str(DEMO_IMAGES_DIR / "demo_query.jpg"),
        'width': 800,
        'height': 600,
        'upload_timestamp': '2024-01-01T12:00:00'
    }

    # Create demo result images
    demo_result_images = [
        {
            'id': 'demo_result_001',
            'filename': 'demo_result_1.jpg',
            'filepath': str(DEMO_IMAGES_DIR / "demo_result_1.jpg"),
            'width': 800,
            'height': 600,
            'similarity_score': 0.95,
            'rank': 1
        },
        {
            'id': 'demo_result_002',
            'filename': 'demo_result_2.jpg',
            'filepath': str(DEMO_IMAGES_DIR / "demo_result_2.jpg"),
            'width': 800,
            'height': 600,
            'similarity_score': 0.87,
            'rank': 2
        },
        {
            'id': 'demo_result_003',
            'filename': 'demo_result_3.jpg',
            'filepath': str(DEMO_IMAGES_DIR / "demo_result_3.jpg"),
            'width': 800,
            'height': 600,
            'similarity_score': 0.79,
            'rank': 3
        },
        {
            'id': 'demo_result_004',
            'filename': 'demo_result_4.jpg',
            'filepath': str(DEMO_IMAGES_DIR / "demo_result_4.jpg"),
            'width': 800,
            'height': 600,
            'similarity_score': 0.73,
            'rank': 4
        }
    ]

    # Create comparison data structure
    comparison_data = {
        'query_image': demo_query_image,
        'result_images': demo_result_images,
        'comparison_timestamp': '2024-11-06 11:00:00',
        'is_demo': True
    }

    # Store in session state
    st.session_state.comparison_data = comparison_data
    st.session_state.current_comparison_index = 0
    st.session_state.query_image_zoom = 1.0
    st.session_state.query_image_offset = (0, 0)
    st.session_state.result_image_zoom = 1.0
    st.session_state.result_image_offset = (0, 0)


# Export for use in main application
__all__ = ['show_comparison_page', 'initiate_comparison']
