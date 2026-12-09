import io
import unittest
import zipfile

from backend.app import app


class SmartDocumentAnalyzerTests(unittest.TestCase):

    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_health_endpoint(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "healthy")

    def test_invalid_json_bodies_rejected(self):
        invalid_bodies = [
            "{invalid json}",
            "[1, 2, 3]",
            '"hello"',
            "null",
        ]

        for body in invalid_bodies:
            with self.subTest(body=body):
                response = self.client.post(
                    "/analyze",
                    data=body,
                    content_type="application/json"
                )

                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.json)

    def test_valid_text_analysis(self):
        text = (
            "Warehouse inventory management requires accurate "
            "stock records. Inventory management improves "
            "warehouse operations."
        )

        response = self.client.post(
            "/analyze",
            json={"text": text}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "success")

        analysis = response.json["analysis"]

        self.assertEqual(analysis["word_count"], 12)
        self.assertEqual(analysis["character_count"], 115)
        self.assertEqual(analysis["unique_words"], 9)

    def test_empty_text_rejected(self):
        response = self.client.post(
            "/analyze",
            json={"text": ""}
        )

        self.assertEqual(response.status_code, 400)

    def test_whitespace_text_rejected(self):
        response = self.client.post(
            "/analyze",
            json={"text": "   "}
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_text_type_rejected(self):
        response = self.client.post(
            "/analyze",
            json={"text": 123}
        )

        self.assertEqual(response.status_code, 400)

    def test_valid_txt_upload(self):
        response = self.client.post(
            "/analyze",
            data={
                "file": (
                    io.BytesIO(b"Warehouse stock records are important."),
                    "warehouse.txt"
                )
            },
            content_type="multipart/form-data"
        )

        try:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json["status"], "success")
        finally:
            response.close()

    def test_unsupported_file_type_rejected(self):
        response = self.client.post(
            "/analyze",
            data={
                "file": (
                    io.BytesIO(b"Sample document"),
                    "document.exe"
                )
            },
            content_type="multipart/form-data"
        )

        self.assertEqual(response.status_code, 400)

    def test_empty_file_rejected(self):
        response = self.client.post(
            "/analyze",
            data={
                "file": (
                    io.BytesIO(b""),
                    "empty.txt"
                )
            },
            content_type="multipart/form-data"
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_utf8_file_rejected(self):
        response = self.client.post(
            "/analyze",
            data={
                "file": (
                    io.BytesIO(b"\xff\xfe\xfa"),
                    "invalid.txt"
                )
            },
            content_type="multipart/form-data"
        )

        self.assertEqual(response.status_code, 400)

    def test_oversized_file_rejected(self):
        large_content = b"A" * (5 * 1024 * 1024 + 1)

        response = self.client.post(
            "/analyze",
            data={
                "file": (
                    io.BytesIO(large_content),
                    "large.txt"
                )
            },
            content_type="multipart/form-data"
        )

        try:
            self.assertEqual(response.status_code, 413)
        finally:
            response.close()
            response.request.input_stream.close()

    def test_frontend_routes(self):
        routes = [
            "/",
            "/style.css",
            "/script.js"
        ]

        for route in routes:
            with self.subTest(route=route):
                response = self.client.get(route)
                try:
                    self.assertEqual(response.status_code, 200)
                finally:
                    response.close()


    def test_pdf_at_5mb_limit_is_accepted(self):
        objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        ]
        stream = b"BT /F1 12 Tf 50 250 Td (Warehouse inventory management) Tj ET"
        objects.append(
            b"<< /Length " + str(len(stream)).encode()
            + b" >>\nstream\n" + stream + b"\nendstream"
        )

        pdf = bytearray(b"%PDF-1.4\n")
        offsets = [0]

        for number, obj in enumerate(objects, 1):
            offsets.append(len(pdf))
            pdf.extend(f"{number} 0 obj\n".encode())
            pdf.extend(obj + b"\nendobj\n")

        target_size = 5 * 1024 * 1024

        xref = bytearray(
            f"xref\n0 {len(objects) + 1}\n".encode()
        )
        xref.extend(b"0000000000 65535 f \n")

        for offset in offsets[1:]:
            xref.extend(f"{offset:010d} 00000 n \n".encode())

        padding = 0
        for _ in range(10):
            xref_offset = len(pdf) + padding
            trailer = (
                f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
                f"startxref\n{xref_offset}\n%%EOF".encode()
            )
            new_padding = target_size - len(pdf) - len(xref) - len(trailer)

            if new_padding == padding:
                break

            padding = new_padding
        else:
            raise RuntimeError("Could not calculate exact PDF size")

        if padding < 0:
            raise RuntimeError("PDF fixture already exceeds 5 MB")

        pdf.extend(b"\n" * padding)
        xref_offset = len(pdf)

        trailer = (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF".encode()
        )

        pdf.extend(xref)
        pdf.extend(trailer)

        assert len(pdf) == target_size, "PDF fixture is not exactly 5 MB"

        response = self.client.post(
            "/analyze",
            data={"file": (io.BytesIO(bytes(pdf)), "large-warehouse.pdf")},
            content_type="multipart/form-data"
        )

        try:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json["status"], "success")
        finally:
            response.close()
            response.request.input_stream.close()

    def test_valid_pdf_upload(self):
        objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        ]
        stream = b"BT /F1 12 Tf 50 250 Td (Warehouse inventory management) Tj ET"
        objects.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")

        pdf = bytearray(b"%PDF-1.4\n")
        offsets = [0]

        for number, obj in enumerate(objects, 1):
            offsets.append(len(pdf))
            pdf.extend(f"{number} 0 obj\n".encode())
            pdf.extend(obj + b"\nendobj\n")

        xref_offset = len(pdf)
        pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode())
        pdf.extend(b"0000000000 65535 f \n")

        for offset in offsets[1:]:
            pdf.extend(f"{offset:010d} 00000 n \n".encode())

        pdf.extend(
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF".encode()
        )

        response = self.client.post(
            "/analyze",
            data={"file": (io.BytesIO(bytes(pdf)), "warehouse.pdf")},
            content_type="multipart/form-data"
        )

        self.assertEqual(response.status_code, 200)

    def test_valid_docx_upload(self):
        content_types = b"""<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""

        relationships = b"""<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

        document_xml = (
            b'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            b'<w:body><w:p><w:r><w:t>Warehouse inventory management</w:t>'
            b'</w:r></w:p></w:body></w:document>'
        )

        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as document:
            document.writestr("[Content_Types].xml", content_types)
            document.writestr("_rels/.rels", relationships)
            document.writestr("word/document.xml", document_xml)

        response = self.client.post(
            "/analyze",
            data={"file": (io.BytesIO(buffer.getvalue()), "warehouse.docx")},
            content_type="multipart/form-data"
        )

        self.assertEqual(response.status_code, 200)
    def test_corrupted_pdf_rejected(self):
        response = self.client.post(
            "/analyze",
            data={"file": (io.BytesIO(b"Not a PDF"), "broken.pdf")},
            content_type="multipart/form-data"
        )

        self.assertEqual(response.status_code, 400)

    def test_corrupted_docx_rejected(self):
        response = self.client.post(
            "/analyze",
            data={"file": (io.BytesIO(b"Not a DOCX"), "broken.docx")},
            content_type="multipart/form-data"
        )

        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
