"""
Image viewer component for Image Library Management and Retrieval.

This module provides reusable components for displaying images with
various viewing options including thumbnail and full-size modes.
"""

import streamlit as st
import base64
from pathlib import Path
from typing import Optional, Dict, Any
from PIL import Image as PILImage

from app.utils.logging import get_logger

logger = get_logger(__name__)


def display_image(
    image_path: str,
    caption: Optional[str] = None,
    width: Optional[int] = None,
    use_container_width: bool = False,
    caption_position: str = "bottom"
) -> None:
    """
    Display a single image with optional caption.

    Args:
        image_path: Path to the image file
        caption: Optional caption text
        width: Fixed width in pixels (None for auto)
        use_container_width: Whether to use full container width
        caption_position: 'top' or 'bottom'
    """
    try:
        if not Path(image_path).exists():
            st.warning(f"Image not found: {image_path}")
            return

        if caption_position == "top" and caption:
            st.caption(caption)

        if width:
            st.image(image_path, width=width, caption=None if caption_position == "top" else caption)
        elif use_container_width:
            st.image(image_path, use_container_width=True, caption=None if caption_position == "top" else caption)
        else:
            st.image(image_path, caption=None if caption_position == "top" else caption)

    except Exception as e:
        logger.error(f"Error displaying image {image_path}: {str(e)}")
        st.error(f"Error displaying image: {str(e)}")


def display_image_with_metadata(
    image_data: Dict[str, Any],
    thumbnail_path: Optional[str] = None,
    show_metadata: bool = True
) -> None:
    """
    Display an image with its metadata information.

    Args:
        image_data: Dictionary containing image metadata
        thumbnail_path: Optional thumbnail path (uses main image if None)
        show_metadata: Whether to display metadata information
    """
    try:
        # Use thumbnail if available, otherwise use main image
        display_path = thumbnail_path or image_data.get('filepath', '')

        if not display_path or not Path(display_path).exists():
            st.warning(f"Image not found: {display_path}")
            return

        # Create columns for image and metadata
        if show_metadata:
            col1, col2 = st.columns([2, 1])
            with col1:
                _display_image_content(display_path, image_data)
            with col2:
                _display_metadata_content(image_data)
        else:
            _display_image_content(display_path, image_data)

    except Exception as e:
        logger.error(f"Error displaying image with metadata: {str(e)}")
        st.error(f"Error displaying image: {str(e)}")


def _display_image_content(image_path: str, image_data: Dict[str, Any]) -> None:
    """Display the image content only."""
    try:
        # Get image dimensions
        with PILImage.open(image_path) as img:
            width, height = img.size

        # Display image with appropriate sizing
        st.image(
            image_path,
            use_container_width=True,
            caption=f"{image_data.get('filename', 'Unknown')} ({width}x{height})"
        )

    except Exception as e:
        logger.error(f"Error in image content display: {str(e)}")
        st.warning(f"Could not display image: {str(e)}")


def _display_metadata_content(image_data: Dict[str, Any]) -> None:
    """Display image metadata in a sidebar."""
    st.subheader("📋 Image Details")

    # File information
    st.write("**File Information:**")
    st.write(f"• Name: {image_data.get('filename', 'N/A')}")
    st.write(f"• Size: {image_data.get('file_size', 0) / 1024:.1f} KB")
    st.write(f"• Format: {image_data.get('mime_type', 'N/A')}")
    st.write(f"• Dimensions: {image_data.get('width', 0)} x {image_data.get('height', 0)}")

    # Upload information
    upload_time = image_data.get('upload_timestamp', '')
    if upload_time:
        try:
            from datetime import datetime
            dt = datetime.fromisoformat(upload_time.replace('Z', '+00:00'))
            st.write(f"• Uploaded: {dt.strftime('%Y-%m-%d %H:%M:%S')}")
        except:
            st.write(f"• Uploaded: {upload_time}")

    # Model information
    model = image_data.get('model_used', 'N/A')
    if model:
        st.write(f"• Model: {model}")

    # Tags
    tags = image_data.get('tags', [])
    if tags:
        st.write("• Tags:")
        for tag in tags:
            st.write(f"  - {tag}")


def display_image_grid(
    images_data: list,
    columns: int = 4,
    show_metadata: bool = False,
    on_image_click: Optional[callable] = None
) -> None:
    """
    Display a grid of images.

    Args:
        images_data: List of image metadata dictionaries
        columns: Number of columns in the grid
        show_metadata: Whether to show metadata
        on_image_click: Optional callback for image click events
    """
    try:
        if not images_data:
            st.info("No images to display.")
            return

        # Create grid layout
        cols = st.columns(columns)

        for idx, image_data in enumerate(images_data):
            col = cols[idx % columns]

            with col:
                _display_single_grid_image(image_data, show_metadata, on_image_click)

    except Exception as e:
        logger.error(f"Error displaying image grid: {str(e)}")
        st.error(f"Error displaying images: {str(e)}")


def _display_single_grid_image(
    image_data: Dict[str, Any],
    show_metadata: bool,
    on_image_click: Optional[callable]
) -> None:
    """Display a single image in the grid."""
    try:
        filepath = image_data.get('filepath', '')
        thumbnail_path = image_data.get('thumbnail_path', '')

        if not filepath or not Path(filepath).exists():
            st.warning(f"Image not found: {filepath}")
            return

        # Use thumbnail for grid view
        display_path = thumbnail_path if thumbnail_path and Path(thumbnail_path).exists() else filepath

        # Create clickable image
        if on_image_click:
            if st.button(
                "View",
                key=f"view_{image_data.get('id', idx)}",
                use_container_width=True
            ):
                on_image_click(image_data)
        else:
            st.image(display_path, use_container_width=True)

        # Display filename and basic info
        st.caption(image_data.get('filename', 'Unknown'))

        # Optionally show metadata
        if show_metadata:
            with st.expander("Details"):
                st.write(f"Size: {image_data.get('file_size', 0) / 1024:.1f} KB")
                st.write(f"Format: {image_data.get('mime_type', 'N/A')}")

    except Exception as e:
        logger.error(f"Error displaying grid image: {str(e)}")
        st.warning(f"Could not display image")


def display_thumbnail(
    image_path: str,
    thumbnail_size: tuple = (150, 150),
    clickable: bool = True,
    on_click: Optional[callable] = None
) -> None:
    """
    Display a thumbnail-sized image.

    Args:
        image_path: Path to the image file
        thumbnail_size: Tuple of (width, height) for thumbnail
        clickable: Whether the thumbnail should be clickable
        on_click: Optional callback for click events
    """
    try:
        if not Path(image_path).exists():
            st.warning(f"Image not found: {image_path}")
            return

        if clickable and on_click:
            # Create button for clickable thumbnail
            if st.button("📷", key=f"thumb_{hash(image_path)}"):
                on_click(image_path)
        else:
            # Regular thumbnail display
            st.image(image_path, width=thumbnail_size[0])

    except Exception as e:
        logger.error(f"Error displaying thumbnail {image_path}: {str(e)}")
        st.warning(f"Could not display thumbnail")


def get_image_base64(image_path: str) -> Optional[str]:
    """
    Get base64 encoded string for an image.

    Args:
        image_path: Path to the image file

    Returns:
        Base64 encoded string or None if error
    """
    try:
        if not Path(image_path).exists():
            return None

        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode()

    except Exception as e:
        logger.error(f"Error encoding image to base64: {str(e)}")
        return None
