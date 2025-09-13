import logging
from pynput import keyboard
from selenium import webdriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import StaleElementReferenceException
import time

# Set up logging configuration
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s - %(levelname)s] %(message)s'
)
logger = logging.getLogger(__name__)

def reach_job_count(max_count: int, current_count: int, print_log=True) -> bool:
    if current_count >= max_count:
        if print_log: logger.info(f'Reached maximum job count of {max_count}. Stopping.')
        return True
    return False

def on_press(key: keyboard.Key):
    if key == keyboard.Key.esc:
        logger.info('Pressed escape key. Exiting...')
        exit(0)

def gen_driver() -> webdriver.Chrome:
    try:
        chrome_options = webdriver.ChromeOptions()
        chrome_options.headless = False # Set to True if you want to run headless
        chrome_options.add_argument('--start-maximized')
        driver = webdriver.Chrome(options=chrome_options)
        return driver
    except Exception as e:
        logger.error(f'Error in Driver: {e}')

def verify_job_details_load(driver: webdriver.Chrome, job_name: str, company_name: str):
    """Verifies that the job details panel has loaded and matches the expected job and company names.

    This function waits for the job details panel to appear in the UI, then checks if the displayed job name and company name
    match the provided values. It retries up to a maximum number of times if a stale element is encountered.

    Args:
        driver (webdriver.Chrome): The Selenium Chrome WebDriver instance used to interact with the browser.
        job_name (str): The expected job name to verify in the details panel.
        company_name (str): The expected company name to verify in the details panel.

    Returns:
        WebElement: The details panel WebElement if the job and company names match.
        bool: False if the details panel does not match or if an error occurs after retries.
    """
    MAX_RETRIES = 3
    retry_count = 0

    while retry_count < MAX_RETRIES:
        try:
            # Wait for details panel to be present
            details = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'div:has(> div[data-v-5ad86d4e][data-v-022ac819])'))
            )

            actual_job_name = WebDriverWait(driver, 10).until(
                lambda x: safe_get_text(details, '.company_detail .card-content > div.flex.justify-between > div')
            )
            actual_company_name = WebDriverWait(driver, 10).until(
                lambda x: safe_get_text(details, '.company_detail .card-content .job-detail-media .subtitle')
            )
            if actual_job_name.lower() == job_name.lower() and actual_company_name.lower() == company_name.lower():
                return details
            return False
        except StaleElementReferenceException:
            retry_count += 1
            logger.warning(f'Stale element encountered, retry {retry_count}/{MAX_RETRIES}')
            time.sleep(1)  # Short pause before retry
            continue
        except Exception as e:
            logger.error(f'Error verifying job details: {e}')
            return False

    logger.error(f'Failed to verify job details after {MAX_RETRIES} retries')
    return False

def safe_get_element(parent: WebElement | webdriver.Chrome, selector: str, by=By.CSS_SELECTOR) -> WebElement | None:
    """Safely get element of the parent element from the selector given.

    Args:
        parent (WebElement | webdriver.Chrome): Parent element to search within
        selector (str): CSS selector or other locator to find child elements
        by (By, optional): Locator strategy to use. Defaults to By.CSS_SELECTOR.

    Returns:
        WebElement: The first matching element or None if not found
    """
    try:
        if not parent:
            return None
        elements = parent.find_elements(by, selector)
        return elements[0] if elements else None
    except Exception:
        return None # Return None if unable to find or any error occurs

def safe_get_text(parent: WebElement, selector: str, by=By.CSS_SELECTOR) -> str | None:
    """Safely get text from elements.

    Args:
        parent (webdriver.WebElement): Parent element to search within
        selector (str): CSS selector or other locator to find child elements
        by (By, optional): Locator strategy to use. Defaults to By.CSS_SELECTOR.

    Returns:
        str: Text content of the first matching element or 'Not specified' if not found
    """
    try:
        element = safe_get_element(parent, selector, by)
        return element.text.strip() if element else 'Not specified'
    except Exception:
        return None # Return None if unable to find or any error occurs
