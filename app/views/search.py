"""
Search page component for Image Library Management and Retrieval.

This page provides interface for similarity search functionality using
computer vision models to find visually similar images.
"""

import sys
from pathlib import Path

# Add app directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
import time
from typing import List, Dict, Any, Optional

from services.image_service import ImageService
from services.similarity_service import SimilarityService
from utils.config import get_config
from utils.logging import get_logger, handle_exceptions

logger = get_logger(__name__)


def show_search_page():
    """Display the similarity search page."""
    try:
        # Initialize services
        image_service = ImageService()
        similarity_service = SimilarityService()
        config = get_config()

        # Display search capabilities
        _show_search_capabilities(similarity_service)

        st.markdown("---")

        # Search configuration
        query_image_id, model_selection, search_params, uploaded_file = _show_search_controls()

        # Handle uploaded file
        if uploaded_file:
            query_image_id = _handle_uploaded_image(uploaded_file, image_service)

        st.markdown("---")

        # Execute search
        if query_image_id and st.button("🔍 Find Similar Images", type="primary"):
            _execute_similarity_search(
                query_image_id=query_image_id,
                model=model_selection,
                threshold=search_params['threshold'],
                max_results=search_params['max_results'],
                similarity_service=similarity_service
            )

        st.markdown("---")

        # Recent searches
        _show_recent_searches(similarity_service)

        st.markdown("---")

        # Advanced Tools
        _show_advanced_tools(similarity_service, model_selection)

    except Exception as e:
        logger.error(f"Search page error: {e}")
        st.error(f"An error occurred: {e}")
        st.error("Please try again or check the application logs for details.")


def _show_advanced_tools(similarity_service: SimilarityService, selected_model: str) -> None:
    """Display advanced maintenance tools."""
    with st.expander("🛠️ Advanced Tools"):
        st.write("Perform maintenance tasks for the similarity search system.")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Embeddings Management**")
            if st.button("🔄 Recompute All Embeddings", help=f"Force regenerate embeddings for all images in the library using {selected_model}"):
                try:
                    with st.spinner(f"Recomputing embeddings using {selected_model}..."):
                        stats = similarity_service.precompute_embeddings(model=selected_model)
                        st.success(f"Successfully processed {stats['processed']} images!")
                        if stats['errors'] > 0:
                            st.warning(f"Failed to process {stats['errors']} images.")
                except Exception as e:
                    st.error(f"Failed to recompute embeddings: {e}")
                    
        with col2:
            st.write("**System Status**")
            if st.button("📊 Refresh Statistics"):
                st.rerun()


def _show_search_capabilities(similarity_service: SimilarityService) -> None:
    """Display search capabilities and model information."""
    st.subheader("🎯 Search Capabilities")

    capabilities = similarity_service.get_capabilities()
    active_model = capabilities.get('active_model', 'vit')

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Active Model", active_model.title() if active_model else "N/A")

    with col2:
        available_models = len(capabilities.get('available_models', []))
        st.metric("Available Models", available_models)

    with col3:
        loaded_models = len(capabilities.get('loaded_models', []))
        st.metric("Loaded Models", loaded_models)


def _show_search_controls() -> tuple:
    """Show search configuration controls."""
    st.subheader("⚙️ Search Configuration")

    # Image selection method
    search_method = st.radio(
        "Choose search method:",
        ("Select from Library", "Upload an Image"),
        horizontal=True
    )

    query_image_id = None
    uploaded_file = None

    if search_method == "Select from Library":
        query_image_id = _show_library_selector()
    else:
        uploaded_file = st.file_uploader(
            "Upload an image for similarity search",
            type=['jpg', 'jpeg', 'png'],
            help="Upload an image to find visually similar ones in the library"
        )
        if uploaded_file:
            st.image(uploaded_file, caption="Uploaded Query Image", width=200)

    # Model and search parameters
    model_selection, search_params = _show_search_parameters()

    return query_image_id, model_selection, search_params, uploaded_file


def _show_library_selector() -> Optional[str]:
    """Display the dropdown to select an image from the library."""
    try:
        image_service = ImageService()
        images_data = image_service.list_images(page=1, limit=100)
        images = images_data.get('images', [])

        if not images:
            st.warning("📭 No images in library. Please upload images first.")
            return None

        image_options = {
            f"{img.get('filename', 'Unknown')} ({img.get('width', 0)}x{img.get('height', 0)})": img['id']
            for img in images
        }

        selected_label = st.selectbox(
            "Choose an image from the library:",
            options=list(image_options.keys())
        )
        query_image_id = image_options.get(selected_label)

        if query_image_id:
            selected_img = next((img for img in images if img['id'] == query_image_id), None)
            if selected_img and selected_img.get('thumbnail_path'):
                st.image(selected_img['thumbnail_path'], caption="Selected Query Image", width=200)

        return query_image_id

    except Exception as e:
        logger.error(f"Failed to load library images: {e}")
        st.error(f"Failed to load library images: {e}")
        return None


def _show_search_parameters() -> tuple:
    """Display controls for model selection and search parameters."""
    st.write("**🤖 Computer Vision Model:**")
    model_selection = st.selectbox(
        "Select AI model:",
        options=['vit', 'resnet', 'osnet'],
        index=0,
        help="ViT (global features), ResNet (local patterns), or OSNet (Person Re-ID)"
    )

    st.write("**🎛️ Search Parameters:**")
    col1, col2 = st.columns(2)
    with col1:
        threshold = st.slider("Similarity Threshold", 0.0, 1.0, 0.7, 0.05)
    with col2:
        max_results = st.slider("Maximum Results", 5, 100, 20, 5)

    return model_selection, {'threshold': threshold, 'max_results': max_results}


@handle_exceptions(logger)
def _handle_uploaded_image(uploaded_file, image_service: ImageService) -> Optional[str]:
    """Handle uploaded image and return its ID."""
    with st.spinner("Processing uploaded image..."):
        try:
            # Save the uploaded file to a temporary path
            temp_path = Path(f"/tmp/{uploaded_file.name}")
            with open(temp_path, "wb") as f:
                f.write(uploaded_file.getbuffer())

            # Add image to the library
            result = image_service.add_image(str(temp_path))
            image_id = result.get('image_id')

            if image_id:
                st.success("Image uploaded and added to the library successfully!")
                return image_id
            else:
                st.error(f"Failed to process image: {result.get('error', 'Unknown error')}")
                return None
        finally:
            # Clean up the temporary file
            if 'temp_path' in locals() and temp_path.exists():
                temp_path.unlink()


def _execute_similarity_search(query_image_id: str, model: str,
                              threshold: float, max_results: int,
                              similarity_service: SimilarityService) -> None:
    """Execute similarity search and display results."""
    try:
        st.subheader("🔎 Search Results")

        with st.spinner("🔍 Searching for similar images..."):
            results = similarity_service.search(
                query_image_id=query_image_id,
                model=model,
                similarity_threshold=threshold,
                max_results=max_results
            )

        col1, col2, col3 = st.columns(3)
        col1.metric("Model Used", results.get('model_used', model).upper())
        col2.metric("Results Found", len(results.get('results', [])))
        col3.metric("Execution Time", f"{results.get('execution_time_ms', 0):.1f} ms")

        if results.get('results'):
            _display_search_results(results['results'])
        else:
            st.info("🔍 No similar images found. Try a lower similarity threshold.")

        # Store recent search
        if 'recent_searches' not in st.session_state:
            st.session_state.recent_searches = []
        
        search_summary = {
            'query_id': results.get('query_id'),
            'timestamp': time.time(),
            'model': model,
            'results_count': len(results.get('results', []))
        }
        st.session_state.recent_searches.insert(0, search_summary)
        st.session_state.recent_searches = st.session_state.recent_searches[:10]

    except Exception as e:
        logger.error(f"Similarity search error: {e}")
        st.error(f"Similarity search failed: {e}")


def _display_search_results(results: List[Dict[str, Any]]) -> None:
    """Display search results in a grid layout."""
    st.write("---")
    cols_per_row = 4
    for i in range(0, len(results), cols_per_row):
        cols = st.columns(cols_per_row)
        for j, result in enumerate(results[i:i + cols_per_row]):
            with cols[j]:
                _display_result_card(result)


def _display_result_card(result: Dict[str, Any]) -> None:
    """Display a single search result card."""
    try:
        score = result.get('similarity_score', 0.0)
        score_emoji = "🟢" if score >= 0.9 else "🟡" if score >= 0.8 else "🟠"
        
        with st.container():
            if result.get('thumbnail_url'):
                st.image(result['thumbnail_url'], caption=f"Similarity: {score:.3f}")
            st.write(f"**{result.get('filename', 'Unknown')}**")
            st.caption(f"{score_emoji} Score: {score:.3f}")

    except Exception as e:
        logger.error(f"Result card display error: {e}")


def _show_recent_searches(similarity_service: SimilarityService) -> None:
    """Display recent searches."""
    st.subheader("📜 Recent Searches")
    if 'recent_searches' in st.session_state and st.session_state.recent_searches:
        for search in st.session_state.recent_searches[:5]:
            col1, col2, col3 = st.columns([2, 1, 1])
            with col1:
                st.write(f"🔍 Search at {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(search['timestamp']))}")
            with col2:
                st.write(f"Model: {search['model'].upper()}")
            with col3:
                st.write(f"Results: {search['results_count']}")
    else:
        st.info("📭 No recent searches yet.")

__all__ = ['show_search_page']
