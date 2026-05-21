#!/usr/bin/env python3
"""
PDF to IIIF Converter
Converts PDF documents to IIIF format, processing one page at a time.
"""

import os
import json
import argparse
from pathlib import Path
from typing import Optional, Dict, Any
from pdf2image import convert_from_path
from PIL import Image


class PDFtoIIIFConverter:
    """Convert PDF pages to IIIF-compatible images one at a time."""
    
    def __init__(
        self,
        pdf_path: str,
        output_dir: str = "iiif_output",
        base_url: str = "http://localhost:8000",
        dpi: int = 300,
        image_format: str = "jpg",
        quality: int = 85
    ):
        """
        Initialize the converter.
        
        Args:
            pdf_path: Path to the PDF file
            output_dir: Directory to save IIIF images
            base_url: Base URL for the IIIF image server
            dpi: DPI for image conversion (higher = better quality)
            image_format: Output format ('jpg' or 'png')
            quality: JPEG quality (1-100, only for jpg)
        """
        self.pdf_path = pdf_path
        self.output_dir = output_dir
        self.base_url = base_url.rstrip('/')
        self.dpi = dpi
        self.image_format = image_format.lower()
        self.quality = quality
        self.pages_data = []
        
        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        
        os.makedirs(output_dir, exist_ok=True)
    
    def convert_page(self, page_num: int) -> Optional[Dict[str, Any]]:
        """
        Convert a single PDF page to an image.
        
        Args:
            page_num: Page number (0-indexed)
            
        Returns:
            Dictionary with page information or None if conversion fails
        """
        try:
            print(f"Converting page {page_num + 1}...")
            
            # Convert single page
            images = convert_from_path(
                self.pdf_path,
                dpi=self.dpi,
                first_page=page_num + 1,
                last_page=page_num + 1
            )
            
            if not images:
                print(f"Failed to convert page {page_num + 1}")
                return None
            
            image = images[0]
            
            # Generate filename
            filename = f"page_{page_num:04d}.{self.image_format}"
            filepath = os.path.join(self.output_dir, filename)
            
            # Save image
            if self.image_format == 'jpg':
                image.convert('RGB').save(
                    filepath,
                    quality=self.quality,
                    optimize=True
                )
            else:
                image.save(filepath, optimize=True)
            
            # Get image dimensions
            img = Image.open(filepath)
            width, height = img.size
            
            page_info = {
                "page": page_num + 1,
                "filename": filename,
                "filepath": filepath,
                "width": width,
                "height": height,
                "url": f"{self.base_url}/{filename}"
            }
            
            print(f"✓ Saved page {page_num + 1}: {filename} ({width}x{height})")
            return page_info
            
        except Exception as e:
            print(f"✗ Error converting page {page_num + 1}: {e}")
            return None
    
    def convert_all_pages(self, max_pages: Optional[int] = None) -> list:
        """
        Convert all pages in the PDF.
        
        Args:
            max_pages: Maximum number of pages to convert (None = all)
            
        Returns:
            List of page information dictionaries
        """
        print(f"Starting PDF to IIIF conversion: {self.pdf_path}")
        print(f"Output directory: {self.output_dir}")
        print(f"DPI: {self.dpi}, Format: {self.image_format}")
        print()
        
        # Get total page count (quick estimation)
        images = convert_from_path(self.pdf_path, dpi=150)
        total_pages = len(images)
        del images  # Free memory
        
        if max_pages:
            total_pages = min(total_pages, max_pages)
        
        print(f"Total pages to convert: {total_pages}\n")
        
        # Convert pages one at a time
        for page_num in range(total_pages):
            page_info = self.convert_page(page_num)
            if page_info:
                self.pages_data.append(page_info)
        
        print(f"\n✓ Conversion complete! {len(self.pages_data)} pages converted.\n")
        return self.pages_data
    
    def generate_iiif_manifest(
        self,
        manifest_id: str = "manifest",
        title: str = "Document",
        description: str = ""
    ) -> Dict[str, Any]:
        """
        Generate a IIIF Presentation API v3 manifest.
        
        Args:
            manifest_id: Identifier for the manifest
            title: Title of the document
            description: Description of the document
            
        Returns:
            IIIF manifest dictionary
        """
        manifest = {
            "@context": "http://iiif.io/api/presentation/3/context.json",
            "id": f"{self.base_url}/{manifest_id}.json",
            "type": "Manifest",
            "label": {
                "en": [title]
            },
            "summary": {
                "en": [description]
            } if description else None,
            "items": []
        }
        
        # Add canvases for each page
        for idx, page in enumerate(self.pages_data):
            canvas = {
                "id": f"{self.base_url}/canvas/{page['page']}",
                "type": "Canvas",
                "label": {
                    "en": [f"Page {page['page']}"]
                },
                "width": page['width'],
                "height": page['height'],
                "items": [
                    {
                        "id": f"{self.base_url}/annotation/{page['page']}",
                        "type": "AnnotationPage",
                        "items": [
                            {
                                "id": f"{self.base_url}/annotation/{page['page']}/image",
                                "type": "Annotation",
                                "motivation": "painting",
                                "body": {
                                    "id": page['url'],
                                    "type": "Image",
                                    "format": f"image/{self.image_format}",
                                    "width": page['width'],
                                    "height": page['height']
                                },
                                "target": f"{self.base_url}/canvas/{page['page']}"
                            }
                        ]
                    }
                ]
            }
            manifest["items"].append(canvas)
        
        # Remove None values
        if manifest["summary"] is None:
            del manifest["summary"]
        
        return manifest
    
    def save_manifest(
        self,
        filename: str = "manifest.json",
        manifest_id: str = "manifest",
        title: str = "Document",
        description: str = ""
    ) -> str:
        """
        Save the IIIF manifest to a JSON file.
        
        Args:
            filename: Name of the manifest file
            manifest_id: Identifier for the manifest
            title: Title of the document
            description: Description of the document
            
        Returns:
            Path to the saved manifest file
        """
        manifest = self.generate_iiif_manifest(manifest_id, title, description)
        filepath = os.path.join(self.output_dir, filename)
        
        with open(filepath, 'w') as f:
            json.dump(manifest, f, indent=2)
        
        print(f"✓ IIIF manifest saved: {filepath}")
        return filepath


def main():
    """Command-line interface for PDF to IIIF conversion."""
    parser = argparse.ArgumentParser(
        description="Convert PDF documents to IIIF format (one page at a time)"
    )
    
    parser.add_argument(
        "pdf",
        help="Path to the PDF file"
    )
    parser.add_argument(
        "-o", "--output",
        default="iiif_output",
        help="Output directory (default: iiif_output)"
    )
    parser.add_argument(
        "-b", "--base-url",
        default="http://localhost:8000",
        help="Base URL for IIIF images (default: http://localhost:8000)"
    )
    parser.add_argument(
        "-d", "--dpi",
        type=int,
        default=300,
        help="DPI for image conversion (default: 300)"
    )
    parser.add_argument(
        "-f", "--format",
        choices=["jpg", "png"],
        default="jpg",
        help="Output image format (default: jpg)"
    )
    parser.add_argument(
        "-q", "--quality",
        type=int,
        default=85,
        help="JPEG quality 1-100 (default: 85, only for jpg)"
    )
    parser.add_argument(
        "-m", "--max-pages",
        type=int,
        default=None,
        help="Maximum number of pages to convert (default: all)"
    )
    parser.add_argument(
        "-t", "--title",
        default="Document",
        help="Title for the IIIF manifest (default: Document)"
    )
    parser.add_argument(
        "-s", "--description",
        default="",
        help="Description for the IIIF manifest"
    )
    parser.add_argument(
        "--manifest-only",
        action="store_true",
        help="Only generate manifest from existing images"
    )
    
    args = parser.parse_args()
    
    try:
        converter = PDFtoIIIFConverter(
            pdf_path=args.pdf,
            output_dir=args.output,
            base_url=args.base_url,
            dpi=args.dpi,
            image_format=args.format,
            quality=args.quality
        )
        
        if not args.manifest_only:
            # Convert PDF to images
            converter.convert_all_pages(max_pages=args.max_pages)
        else:
            # Load existing images
            image_files = sorted(
                [f for f in os.listdir(args.output) 
                 if f.lower().endswith(('.jpg', '.png', '.jpeg'))]
            )
            for filename in image_files:
                filepath = os.path.join(args.output, filename)
                img = Image.open(filepath)
                width, height = img.size
                page_num = len(converter.pages_data) + 1
                converter.pages_data.append({
                    "page": page_num,
                    "filename": filename,
                    "filepath": filepath,
                    "width": width,
                    "height": height,
                    "url": f"{args.base_url}/{filename}"
                })
        
        # Generate and save manifest
        if converter.pages_data:
            converter.save_manifest(
                filename="manifest.json",
                manifest_id="manifest",
                title=args.title,
                description=args.description
            )
        else:
            print("No pages to create manifest from.")
        
    except Exception as e:
        print(f"Error: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())
