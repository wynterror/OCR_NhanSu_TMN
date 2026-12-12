from PIL import Image

from app import ocr


def test_word_offsets_boxes_and_reading_order(monkeypatch):
    monkeypatch.setattr(ocr, 'available_languages', lambda: ['vie', 'eng'])
    data = {
        'text': ['1234', 'SĐT:', '0901', 'Điều', '1.'],
        'conf': ['30', '91', '95', '96', '97'],
        'page_num': [1] * 5, 'block_num': [2, 2, 2, 1, 1],
        'par_num': [1] * 5, 'line_num': [1] * 5,
        'left': [150, 10, 90, 10, 80], 'top': [90, 90, 90, 20, 20],
        'width': [40] * 5, 'height': [20] * 5,
    }
    configs = []
    def recognize(_image, **kwargs):
        configs.append(kwargs)
        return data
    monkeypatch.setattr(ocr.pytesseract, 'image_to_data', recognize)
    result = ocr.ocr_image_details(Image.new('RGB', (1200, 300), 'white'))
    assert result.text == 'Điều 1.\nSĐT: 0901 1234'
    assert configs[0]['lang'] == 'vie+eng'
    assert configs[0]['config'] == '--oem 1 --psm 3'
    for word in result.words:
        assert result.text[word['start']:word['end']] == word['text']
        assert word['width'] > 0 and word['height'] > 0


def test_legacy_tuple_contract(monkeypatch):
    details = ocr.OCRResult('Điều 1.', 90.0, [], 'vie+eng', 3, 0.1, 1)
    monkeypatch.setattr(ocr, 'ocr_image_details', lambda image: details)
    assert ocr.ocr_image(Image.new('RGB', (100, 100))) == ('Điều 1.', 90.0)
