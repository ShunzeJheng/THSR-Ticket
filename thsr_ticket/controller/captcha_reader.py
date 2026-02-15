import cv2
import pytesseract
import re
import numpy as np

def process_captcha(image_path: str) -> str:
    image = cv2.imread(image_path, cv2.IMREAD_COLOR)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    cv2.imwrite('debug_gray.png', gray)  # debug

    results = []

    # 1. CLAHE自動對比度
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
    enhanced = clahe.apply(gray)
    cv2.imwrite('debug_clahe.png', enhanced)
    code_clahe = pytesseract.image_to_string(
        enhanced, config='--psm 7 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    ).strip()
    print(f'CLAHE(psm7)：{code_clahe}')
    results.append(code_clahe)

    # 2. 銳化影像
    sharpen = cv2.filter2D(enhanced, -1, np.array([[0,-1,0],[-1,5,-1],[0,-1,0]]))
    cv2.imwrite('debug_sharpen.png', sharpen)
    code_sharpen = pytesseract.image_to_string(
        sharpen, config='--psm 7 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    ).strip()
    print(f'銳化(psm7)：{code_sharpen}')
    results.append(code_sharpen)

    # 3. OTSU 二值化
    _, binary = cv2.threshold(sharpen, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    cv2.imwrite('debug_binary.png', binary)
    code_bin = pytesseract.image_to_string(
        binary, config='--psm 10 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    ).strip()
    print(f'OTSU二值化(psm10)：{code_bin}')
    results.append(code_bin)

    # 4. TOZERO 二值化
    _, tozero = cv2.threshold(sharpen, 150, 255, cv2.THRESH_TOZERO)
    cv2.imwrite('debug_tozero.png', tozero)
    code_tozero = pytesseract.image_to_string(
        tozero, config='--psm 7 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    ).strip()
    print(f'TOZERO二值化(psm7)：{code_tozero}')
    results.append(code_tozero)

    # 5. 反相二值化
    _, inv_binary = cv2.threshold(sharpen, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    cv2.imwrite('debug_inv_binary.png', inv_binary)
    code_inv = pytesseract.image_to_string(
        inv_binary, config='--psm 7 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    ).strip()
    print(f'反相二值化(psm7)：{code_inv}')
    results.append(code_inv)

    # 6. 膨脹強化字元
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2,2))
    dilated = cv2.dilate(binary, kernel, iterations=1)
    cv2.imwrite('debug_dilated.png', dilated)
    code_dilated = pytesseract.image_to_string(
        dilated, config='--psm 7 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    ).strip()
    print(f'膨脹二值化(psm7)：{code_dilated}')
    results.append(code_dilated)

    # 7. 放大圖片再辨識
    enlarged = cv2.resize(dilated, None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR)
    cv2.imwrite('debug_enlarged.png', enlarged)
    code_enlarged = pytesseract.image_to_string(
        enlarged, config='--psm 6 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    ).strip()
    print(f'放大膨脹二值化(psm6)：{code_enlarged}')
    results.append(code_enlarged)

    # 只保留大寫英數字
    results = [re.sub(r'[^A-Z0-9]', '', r) for r in results]
    best = max(results, key=len)
    print(f'最佳辨識結果：{best}')
    return best

if __name__ == "__main__":
    process_captcha('captcha.png')