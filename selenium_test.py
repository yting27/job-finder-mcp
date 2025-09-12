from selenium import webdriver
from selenium.webdriver.common.by import By
import time
import json
from datetime import datetime
from selenium.webdriver import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from pynput import keyboard
from selenium.webdriver.support.relative_locator import locate_with
from selenium_stealth import stealth


def on_press(key):
    if key == keyboard.Key.esc:
        print("You Pressed Escape Key. Exiting...")
        exit(0)

def gen_driver():
    try:
        chrome_options = webdriver.ChromeOptions()
        chrome_options.headless = False # Set to True if you want to run headless
        chrome_options.add_argument("--start-maximized")
        driver = webdriver.Chrome(options=chrome_options)
        return driver
    except Exception as e:
        print("Error in Driver: ", e)

def details_with_two_h2(driver: object, job_name: str, company_name: str):
    block = driver.find_element(By.CSS_SELECTOR, "div:has(> div[data-v-5ad86d4e][data-v-022ac819])")
    try:
        job_name_h2 = block.find_element(By.CSS_SELECTOR, ".card-content h2")
        company_name_h2 = block.find_element(By.CSS_SELECTOR, ".card-content .job-detail-media h2")
        if job_name_h2.text.strip() == job_name and company_name_h2.text.strip() == company_name:
            return block  # return the matching block
    except:
        return False
    return False  # keep waiting

# Helper function to safely get text from elements
def safe_get_text(parent, selector, by=By.CSS_SELECTOR):
    try:
        elements = parent.find_elements(by, selector)
        return elements[0].text.strip() if elements else "Undisclosed"
    except Exception as e:
        print(f"Warning: Could not extract {selector}: {str(e)}")
        return "Undisclosed"

def main():
    with gen_driver() as driver:
        driver.get("https://www.ricebowl.my/jobsearch/jobs-in-singapore?sortBy=date")
        wait = WebDriverWait(driver, 10)

        # Create a list to store all job data
        jobs_data = []
        try:
            next_link_el = None
            page_num = 1
            while page_num == 1 or next_link_el:
                if next_link_el:
                    # Scroll to bottom of page
                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    time.sleep(1)  # Give time for any dynamic content to load
                    # Then scroll to and click the next button
                    ActionChains(driver).scroll_to_element(next_link_el).move_to_element(next_link_el).click().perform()
                    wait.until(lambda drv: drv.find_element(By.CSS_SELECTOR, "nav.pagination .pagination-link.custom-number.is-current").text.strip() == str(page_num))
                    next_link_el = None

                # Find all job divs with that attribute
                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "section > div > div.mb-4 > div[data-v-0d864af6]")))
                job_lists = driver.find_elements(By.CSS_SELECTOR, "section > div > div.mb-4 > div[data-v-0d864af6]")

                # Loop through each page
                for idx, job_el in enumerate(job_lists, start=1):
                    ActionChains(driver) \
                        .scroll_to_element(job_el) \
                        .move_to_element(job_el) \
                        .perform()
                    job_el.click()
                    job_id = job_el.get_attribute('id')
                    company_name = job_el.find_element(By.ID, f"companyName{job_id}").text.strip()
                    job_href = job_el.find_element(By.ID, f"website_search-{job_id}").get_attribute('href')
                    job_name = job_el.find_element(By.CSS_SELECTOR, f"a[href='{job_href}']").text.strip()

                    # Wait until the element is present in the DOM
                    job_details = wait.until(lambda drv: details_with_two_h2(drv, job_name, company_name))

                    # Extract all fields safely
                    salary = safe_get_text(job_details, ".//span[contains(text(), 'Per Month')]", By.XPATH)
                    commission = safe_get_text(job_details, ".//span[contains(text(), 'Commission:')]", By.XPATH)
                    employment_type = safe_get_text(job_details, "a.jobtype-link")
                    location = safe_get_text(job_details, ".job-location p")
                    requirement = safe_get_text(job_details, "div[data-v-2c4ea2d2][data-v-5ad86d4e].requirement")
                    responsibility = safe_get_text(job_details, "div[data-v-8e1c2d24][data-v-5ad86d4e].responsibilities")
                    benefit = safe_get_text(job_details, "div[data-v-165cfaf2][data-v-5ad86d4e].benefit")
                    skill = safe_get_text(job_details, "div[data-v-17af9a95][data-v-5ad86d4e].skill")

                    # Create job data dictionary
                    job_data = {
                        "id": job_id,
                        "title": job_name,
                        "company": company_name,
                        "salary": salary,
                        "commission": commission,
                        "employment_type": employment_type,
                        "location": location,
                        "requirement": requirement,
                        "responsibility": responsibility,
                        "benefit": benefit,
                        "skill": skill,
                        "url": job_href,
                        "scraped_at": datetime.now().isoformat()
                    }

                    # Add to jobs list
                    jobs_data.append(job_data)

                page_num += 1
                # Try to find the next button, if not found we've reached the last page
                try:
                    next_links = driver.find_elements(By.CSS_SELECTOR, "nav[data-v-c7e84a02] a.pagination-link.pagination-next")
                    next_link_el = next_links[0] if next_links else None
                    if not next_link_el:
                        print("Reached last page or no next button found.")
                except Exception as e:
                    print(f"Could not find next page button: {str(e)}")

        except Exception as e:
            print(f"Error extracting details: {e}")

        # Save after each job in case of interruption
        with open('ricebowl_jobs.json', 'w', encoding='utf-8') as f:
            json.dump({
                "total_jobs": len(jobs_data),
                "jobs": jobs_data
            }, f, ensure_ascii=False, indent=2)

        listener = keyboard.Listener(on_press=on_press)
        listener.start()
        listener.join() # block
        print("End session.")


if __name__ == "__main__":
    main()
