"""
Comparison view component for Image Library Management and Retrieval.

This module provides reusable components for displaying side-by-side image comparisons
with independent zoom, pan controls, and navigation features.
"""

import streamlit as st
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
from PIL import Image as PILImage

from app.utils.logging import get_logger

logger = get_logger(__name__)


def display_comparison_view(
    query_image_data: Dict[str, Any],
    result_images_data: List[Dict[str, Any]],
    show_similarity_scores: bool = True,
    show_navigation: bool = True,
    show_zoom_controls: bool = True,
    max_images_per_view: int = 4,
    key_prefix: str = "comparison_view"
) -> None:
    """
    Display a comprehensive comparison view with multiple result images.

    Args:
        query_image_data: Dictionary containing query image metadata
        result_images_data: List of result image dictionaries
        show_similarity_scores: Whether to display similarity scores
        show_navigation: Whether to show result navigation controls
        show_zoom_controls: Whether to show zoom/pan controls
        max_images_per_view: Maximum number of result images to show per view
        key_prefix: Prefix for component keys
    """
    if not result_images_data:
        st.warning("No result images to display.")
        return

    # Initialize session state for comparison view
    _initialize_comparison_state(key_prefix)

    # Display comparison header
    _show_comparison_header(query_image_data, result_images_data, show_navigation, key_prefix)

    # Display navigation if enabled
    if show_navigation:
        _show_result_navigation(result_images_data, max_images_per_view, key_prefix)

    # Display main comparison view
    _display_main_comparison_area(query_image_data, result_images_data, show_similarity_scores, show_zoom_controls, key_prefix)


def display_side_by_side_comparison(
    query_image_data: Dict[str, Any],
    result_image_data: Dict[str, Any],
    show_controls: bool = True,
    key_prefix: str = "side_by_side"
) -> None:
    """
    Display a simple side-by-side comparison of two images.

    Args:
        query_image_data: Dictionary containing query image metadata
        result_image_data: Dictionary containing result image metadata
        show_controls: Whether to show zoom/pan controls
        key_prefix: Prefix for component keys
    """
    # Initialize session state
    _initialize_comparison_state(key_prefix)

    # Display side-by-side comparison
    col1, col2 = st.columns(2)

    with col1:
        _display_single_image_comparison(
            query_image_data,
            "Query Image",
            f"{key_prefix}_query",
            show_controls
        )

    with col2:
        _display_single_image_comparison(
            result_image_data,
            "Result Image",
            f"{key_prefix}_result",
            show_controls,
            show_similarity_score=True,
            similarity_score=result_image_data.get('similarity_score'),
            rank=result_image_data.get('rank')
        )


def _initialize_comparison_state(key_prefix: str) -> None:
    """Initialize session state variables for comparison view."""
    prefix = f"{key_prefix}_"

    if f"{prefix}zoom_level" not in st.session_state:
        st.session_state[f"{prefix}zoom_level"] = 1.0

    if f"{prefix}pan_x" not in st.session_state:
        st.session_state[f"{prefix}pan_x"] = 0

    if f"{prefix}pan_y" not in st.session_state:
        st.session_state[f"{prefix}pan_y"] = 0

    if f"{prefix}current_image_index" not in st.session_state:
        st.session_state[f"{prefix}current_image_index"] = 0


def _show_comparison_header(query_image_data: Dict[str, Any], result_images_data: List[Dict[str, Any]], show_navigation: bool, key_prefix: str) -> None:
    """Display comparison header with summary information."""
    st.subheader("🔍 Image Comparison")

    col1, col2, col3 = st.columns([1, 2, 1])

    with col1:
        st.write(f"**Query:** {query_image_data.get('filename', 'Unknown')}")

    with col2:
        st.write(f"**Comparing {len(result_images_data)} images**")

    with col3:
        if show_navigation:
            _show_view_controls(key_prefix)


def _show_result_navigation(result_images_data: List[Dict[str, Any]], max_per_view: int, key_prefix: str) -> None:
    """Show navigation controls for browsing through result images."""
    try:
        prefix = f"{key_prefix}_"

        # Calculate navigation state
        current_index = st.session_state.get(f"{prefix}current_image_index", 0)
        total_images = len(result_images_data)
        pages_needed = (total_images + max_per_view - 1) // max_per_view
        current_page = current_index // max_per_view

        # Navigation controls
        st.write("**Navigation**")

        col1, col2, col3 = st.columns([1, 2, 1])

        with col1:
            if st.button("← Previous", disabled=(current_page == 0), key=f"{prefix}prev_page"):
                new_page = max(0, current_page - 1)
                st.session_state[f"{prefix}current_image_index"] = new_page * max_per_view
                st.rerun()

        with col2:
            page_options = [f"Page {i+1}/{pages_needed}" for i in range(pages_needed)]
            selected_page = st.selectbox(
                "Page",
                options=range(pages_needed),
                index=current_page,
                format_func=lambda x: page_options[x],
                key=f"{prefix}page_selector"
            )
            if selected_page != current_page:
                st.session_state[f"{prefix}current_image_index"] = selected_page * max_per_view
                st.rerun()

        with col3:
            if st.button("Next →", disabled=(current_page >= pages_needed - 1), key=f"{prefix}next_page"):
                new_page = min(pages_needed - 1, current_page + 1)
                st.session_state[f"{prefix}current_image_index"] = new_page * max_per_view
                st.rerun()

        # Show which images are being displayed
        start_idx = current_page * max_per_view
        end_idx = min(start_idx + max_per_view, total_images)
        st.caption(f"Showing images {start_idx + 1}-{end_idx} of {total_images}")

    except Exception as e:
        logger.error(f"Result navigation error: {e}")
        st.error(f"Navigation error: {e}")


def _show_view_controls(key_prefix: str) -> None:
    """Show view control buttons."""
    prefix = f"{key_prefix}_"

    col1, col2 = st.columns(2)

    with col1:
        if st.button("🔄 Reset", help="Reset zoom and pan", key=f"{prefix}reset"):
            st.session_state[f"{prefix}zoom_level"] = 1.0
            st.session_state[f"{prefix}pan_x"] = 0
            st.session_state[f"{prefix}pan_y"] = 0
            st.rerun()

    with col2:
        if st.button("📐 Fit", help="Fit image to view", key=f"{prefix}fit"):
            st.session_state[f"{prefix}zoom_level"] = 1.0
            st.session_state[f"{prefix}pan_x"] = 0
            st.session_state[f"{prefix}pan_y"] = 0
            st.rerun()


def _display_main_comparison_area(query_image_data: Dict[str, Any], result_images_data: List[Dict[str, Any]], show_similarity_scores: bool, show_zoom_controls: bool, key_prefix: str) -> None:
    """Display the main comparison area with images."""
    try:
        prefix = f"{key_prefix}_"

        # Get current page of images
        current_index = st.session_state.get(f"{prefix}current_image_index", 0)
        max_per_view = 4
        current_page_images = result_images_data[current_index:current_index + max_per_view]

        # Create comparison layout based on number of images
        if len(current_page_images) <= 2:
            # Two-column layout for 1-2 images
            col1, col2 = st.columns(2)
            columns = [col1, col2]
        elif len(current_page_images) <= 4:
            # Four-column layout for 3-4 images
            col1, col2, col3, col4 = st.columns(4)
            columns = [col1, col2, col3, col4]
        else:
            # Default to three columns
            col1, col2, col3 = st.columns(3)
            columns = [col1, col2, col3]

        # Display query image
        with columns[0]:
            _display_single_image_comparison(
                query_image_data,
                "🔍 Query Image",
                f"{prefix}query",
                show_zoom_controls
            )

        # Display result images
        for i, result_image in enumerate(current_page_images):
            if i + 1 < len(columns):
                with columns[i + 1]:
                    _display_single_image_comparison(
                        result_image,
                        f"🎯 Result #{current_index + i + 1}",
                        f"{prefix}result_{i}",
                        show_zoom_controls,
                        show_similarity_score=show_similarity_scores,
                        similarity_score=result_image.get('similarity_score'),
                        rank=result_image.get('rank')
                    )

        # Display zoom controls if enabled
        if show_zoom_controls:
            _display_zoom_controls(key_prefix)

    except Exception as e:
        logger.error(f"Main comparison area error: {e}")
        st.error(f"Failed to display comparison area: {e}")


def _display_single_image_comparison(
    image_data: Dict[str, Any],
    title: str,
    image_key: str,
    show_controls: bool = True,
    show_similarity_score: bool = False,
    similarity_score: float = None,
    rank: int = None
) -> None:
    """Display a single image with controls and metadata."""
    try:
        # Display title
        st.write(f"**{title}**")

        # Get image path
        image_path = image_data.get('filepath') or image_data.get('thumbnail_path')
        filename = image_data.get('filename', 'Unknown')
        width = image_data.get('width', 0)
        height = image_data.get('height', 0)

        if not image_path or not Path(image_path).exists():
            st.warning(f"Image not found: {filename}")
            return

        # Display controls if enabled
        if show_controls:
            _display_image_controls(image_key)

        # Display image
        try:
            st.image(
                image_path,
                caption=f"{filename} ({width}x{height})",
                use_column_width=True
            )
        except Exception as img_error:
            logger.error(f"Error displaying image {filename}: {img_error}")
            st.error(f"Failed to display image: {filename}")
            return

        # Display metadata
        st.caption(f"**File:** {filename}")
        st.caption(f"**Dimensions:** {width}x{height} pixels")

        # Display similarity score if enabled
        if show_similarity_score and similarity_score is not None:
            score_color, score_text = _get_similarity_styling(similarity_score)
            st.markdown(f"**{score_color} Similarity:** {similarity_score:.3f} ({score_text})")

        # Display rank if available
        if rank is not None:
            st.caption(f"**Rank:** #{rank}")

    except Exception as e:
        logger.error(f"Single image comparison error: {e}")
        st.error(f"Failed to display image: {e}")


def _display_image_controls(image_key: str) -> None:
    """Display zoom and pan controls for an image."""
    prefix = f"{image_key}_"

    # Zoom controls
    col1, col2, col3 = st.columns([1, 2, 1])

    with col1:
        if st.button("🔍-", help="Zoom out", key=f"{prefix}zoom_out"):
            current_zoom = st.session_state.get(f"{prefix}zoom_level", 1.0)
            st.session_state[f"{prefix}zoom_level"] = max(0.1, current_zoom - 0.2)
            st.rerun()

    with col2:
        zoom_value = st.slider(
            "Zoom",
            min_value=0.1,
            max_value=5.0,
            value=st.session_state.get(f"{prefix}zoom_level", 1.0),
            step=0.1,
            key=f"{prefix}zoom_slider"
        )
        st.session_state[f"{prefix}zoom_level"] = zoom_value

    with col3:
        if st.button("🔍+", help="Zoom in", key=f"{prefix}zoom_in"):
            current_zoom = st.session_state.get(f"{prefix}zoom_level", 1.0)
            st.session_state[f"{prefix}zoom_level"] = min(5.0, current_zoom + 0.2)
            st.rerun()

    # Pan controls
    col1, col2, col3, col4, col5 = st.columns(5)

    with col2:
        if st.button("⬅", help="Pan left", key=f"{prefix}pan_left"):
            current_pan_x = st.session_state.get(f"{prefix}pan_x", 0)
            st.session_state[f"{prefix}pan_x"] = current_pan_x - 50
            st.rerun()

    with col3:
        if st.button("⬆", help="Pan up", key=f"{prefix}pan_up"):
            current_pan_y = st.session_state.get(f"{prefix}pan_y", 0)
            st.session_state[f"{prefix}pan_y"] = current_pan_y - 50
            st.rerun()

    with col4:
        if st.button("⬇", help="Pan down", key=f"{prefix}pan_down"):
            current_pan_y = st.session_state.get(f"{prefix}pan_y", 0)
            st.session_state[f"{prefix}pan_y"] = current_pan_y + 50
            st.rerun()

    with col5:
        if st.button("➡", help="Pan right", key=f"{prefix}pan_right"):
            current_pan_x = st.session_state.get(f"{prefix}pan_x", 0)
            st.session_state[f"{prefix}pan_x"] = current_pan_x + 50
            st.rerun()


def _display_zoom_controls(key_prefix: str) -> None:
    """Display global zoom controls for the comparison view."""
    st.markdown("---")
    st.subheader("🎛️ Global Controls")

    prefix = f"{key_prefix}_"

    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("🔍 Zoom All Out", help="Zoom out all images"):
            # Reset zoom for all images
            keys_to_reset = [k for k in st.session_state.keys() if k.endswith('_zoom_level')]
            for key in keys_to_reset:
                st.session_state[key] = max(0.1, st.session_state[key] - 0.5)
            st.rerun()

    with col2:
        if st.button("🔍 Zoom All In", help="Zoom in all images"):
            # Zoom in all images
            keys_to_update = [k for k in st.session_state.keys() if k.endswith('_zoom_level')]
            for key in keys_to_update:
                st.session_state[key] = min(5.0, st.session_state[key] + 0.5)
            st.rerun()

    with col3:
        if st.button("🔄 Reset All", help="Reset all zoom and pan"):
            # Reset all zoom and pan
            keys_to_reset = [k for k in st.session_state.keys() if k.endswith(('_zoom_level', '_pan_x', '_pan_y'))]
            for key in keys_to_reset:
                if key.endswith('_zoom_level'):
                    st.session_state[key] = 1.0
                else:
                    st.session_state[key] = 0
            st.rerun()


def _get_similarity_styling(similarity_score: float) -> Tuple[str, str]:
    """
    Get styling information based on similarity score.

    Args:
        similarity_score: Similarity score (0.0-1.0)

    Returns:
        Tuple of (emoji, text_description)
    """
    if similarity_score >= 0.9:
        return ("🟢", "Excellent")
    elif similarity_score >= 0.8:
        return ("🟡", "Good")
    elif similarity_score >= 0.7:
        return ("🟠", "Fair")
    elif similarity_score >= 0.6:
        return ("🟤", "Weak")
    else:
        return ("🔴", "Very Weak")


def export_comparison_report(comparison_data: Dict[str, Any], filename: str = "comparison_report.html") -> None:
    """
    Export comparison data as an HTML report.

    Args:
        comparison_data: Comparison data dictionary
        filename: Output filename
    """
    try:
        import base64
        from datetime import datetime

        # Create HTML content
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Image Comparison Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .comparison {{ display: flex; margin: 20px 0; }}
                .image {{ flex: 1; margin: 10px; text-align: center; }}
                .image img {{ max-width: 100%; height: auto; }}
                .metadata {{ margin-top: 10px; font-size: 12px; }}
                .similarity {{ font-weight: bold; }}
            </style>
        </head>
        <body>
            <h1>Image Comparison Report</h1>
            <p>Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        """

        # Add query image
        query_image = comparison_data.get('query_image', {})
        html_content += f"""
            <h2>Query Image</h2>
            <div class="image">
                <img src="data:image/jpeg;base64,{_encode_image_to_base64(query_image.get('filepath'))}" alt="{query_image.get('filename', 'Query Image')}">
                <div class="metadata">
                    <strong>Filename:</strong> {query_image.get('filename', 'Unknown')}<br>
                    <strong>Dimensions:</strong> {query_image.get('width', 0)}x{query_image.get('height', 0)}
                </div>
            </div>
        """

        # Add result images
        result_images = comparison_data.get('result_images', [])
        html_content += "<h2>Result Images</h2><div class='comparison'>"

        for result_image in result_images:
            similarity_score = result_image.get('similarity_score', 0)
            score_color = "green" if similarity_score >= 0.8 else "orange" if similarity_score >= 0.6 else "red"

            html_content += f"""
                <div class="image">
                    <img src="data:image/jpeg;base64,{_encode_image_to_base64(result_image.get('filepath'))}" alt="{result_image.get('filename', 'Result Image')}">
                    <div class="metadata">
                        <strong>Filename:</strong> {result_image.get('filename', 'Unknown')}<br>
                        <strong>Rank:</strong> #{result_image.get('rank', 'N/A')}<br>
                        <strong>Dimensions:</strong> {result_image.get('width', 0)}x{result_image.get('height', 0)}<br>
                        <strong class="similarity" style="color: {score_color}">Similarity: {similarity_score:.3f}</strong>
                    </div>
                </div>
            """

        html_content += """
            </div>
        </body>
        </html>
        """

        # Create download button
        st.download_button(
            label="📄 Download HTML Report",
            data=html_content,
            file_name=filename,
            mime="text/html"
        )

    except Exception as e:
        logger.error(f"Export comparison report error: {e}")
        st.error(f"Failed to export comparison report: {e}")


def _encode_image_to_base64(image_path: str) -> str:
    """Encode image to base64 string."""
    try:
        if not image_path or not Path(image_path).exists():
            return ""

        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode()
    except Exception:
        return ""


# Export all functions
__all__ = [
    'display_comparison_view',
    'display_side_by_side_comparison',
    'export_comparison_report'
]
