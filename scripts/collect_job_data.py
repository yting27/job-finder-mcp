from datetime import datetime
from pynput import keyboard
from selenium.webdriver import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
import argparse
import json
import os
import time
import traceback
from typing import Literal

from helper import *


def parse_args():
    parser = argparse.ArgumentParser(description='Scrape jobs from Ricebowl铁饭网')
    parser.add_argument(
        '-o',
        '--output',
        type=str,
        required=True,
        help='Path to output JSON file'
    )
    parser.add_argument(
        '-mj',
        '--max-jobs',
        type=int,
        default=100,
        help='Maximum number of jobs to collect (default: 100)'
    )
    parser.add_argument(
        '-c',
        '--country',
        type=str,
        choices=['Malaysia', 'Singapore', 'Hong Kong'],
        default='Singapore',
        help='Country to search jobs in (default: Singapore)'
    )

    args = parser.parse_args()

    # Validate output directory exists
    output_dir = os.path.dirname(args.output)
    if output_dir and not os.path.exists(output_dir):
        raise ValueError(f'Output directory does not exist: {output_dir}')

    return args

def get_country_url(country: Literal['Malaysia', 'Singapore', 'Hong Kong']) -> str:
    urls = {
        'Malaysia': 'https://www.ricebowl.my/jobsearch/jobs-in-malaysia?sortBy=date',
        'Singapore': 'https://www.ricebowl.my/jobsearch/jobs-in-singapore?sortBy=date',
        'Hong Kong': 'https://www.ricebowl.my/jobsearch/jobs-in-hong-kong?sortBy=date'
    }
    return urls[country]

def main():
    args = parse_args()

    with gen_driver() as driver:
        driver.get(get_country_url(args.country))
        wait = WebDriverWait(driver, 10)
        jobs_data = []

        try:
            # Close cookie banner if present
            close_cookie_btn_el = safe_get_element(driver, 'section[data-v-681715af].cookieControl .cookieControl__close')
            if close_cookie_btn_el:
                close_cookie_btn_el.click()

            next_link_el = None
            page_num = 1
            while page_num == 1 or next_link_el:
                if next_link_el:
                    # Scroll to bottom of page
                    driver.execute_script('window.scrollTo(0, document.body.scrollHeight);')
                    time.sleep(1)

                    # Scroll to and click the next button
                    ActionChains(driver) \
                        .scroll_to_element(next_link_el) \
                        .move_to_element(next_link_el) \
                        .click() \
                        .perform()
                    wait.until(lambda drv: safe_get_text(drv, 'nav.pagination .pagination-link.custom-number.is-current') == str(page_num))
                    next_link_el = None

                # Find all job divs on the left panel
                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'section > div > div.mb-4 > div[data-v-0d864af6]')))
                job_lists = driver.find_elements(By.CSS_SELECTOR, 'section > div > div.mb-4 > div[data-v-0d864af6]')

                # Loop through all jobs in each page
                for job_el in job_lists:
                    # Scroll to and click the job element to load details
                    ActionChains(driver) \
                        .scroll_to_element(job_el) \
                        .move_to_element(job_el) \
                        .perform()
                    time.sleep(1)  # Give time to scroll
                    job_el.click()

                    # Get job name and company name
                    job_id = job_el.get_attribute('id')
                    job_content_el = safe_get_element(job_el, f'website_search-{job_id}', By.ID)
                    assert job_content_el is not None, f'Job summary card element not found for job ID {job_id}'
                    company_name = safe_get_text(job_content_el, f'.job-card-lite .is-capitalize > .text-ellipsis')
                    job_href = job_content_el.get_attribute('href')
                    job_name = safe_get_text(job_el, f'a[href=\'{job_href}\']')

                    # Wait until the element is present in the DOM
                    job_details = wait.until(lambda drv: verify_job_details_load(drv, job_name, company_name))

                    # Extract all fields safely
                    salary = safe_get_text(job_details, './/span[contains(text(), \'Per Month\')]', By.XPATH)
                    commission = safe_get_text(job_details, './/span[contains(text(), \'Commission:\')]', By.XPATH)
                    employment_type = safe_get_text(job_details, 'a.jobtype-link')
                    location = safe_get_text(job_details, '.job-location p')
                    requirement = safe_get_text(job_details, 'div[data-v-2c4ea2d2][data-v-5ad86d4e].requirement')
                    responsibility = safe_get_text(job_details, 'div[data-v-8e1c2d24][data-v-5ad86d4e].responsibilities')
                    benefit = safe_get_text(job_details, 'div[data-v-165cfaf2][data-v-5ad86d4e].benefit')
                    skill = safe_get_text(job_details, 'div[data-v-17af9a95][data-v-5ad86d4e].skill')

                    job_data = {
                        'id': job_id,
                        'title': job_name,
                        'company': company_name,
                        'salary': salary,
                        'commission': commission,
                        'employment_type': employment_type,
                        'location': location,
                        'requirement': requirement,
                        'responsibility': responsibility,
                        'benefit': benefit,
                        'skill': skill,
                        'url': job_href,
                        'scraped_at': datetime.now().isoformat()
                    }
                    logger.info(f"Collected job: {job_name} @ {company_name}") ## Debug purpose
                    jobs_data.append(job_data)

                    if reach_job_count(args.max_jobs, len(jobs_data)):
                        break

                if reach_job_count(args.max_jobs, len(jobs_data), print_log=False):
                    break

                # Try to find the next button, if not found we've reached the last page
                try:
                    next_link_el = safe_get_element(driver, 'nav[data-v-c7e84a02] a.pagination-link.pagination-next')
                    if not next_link_el:
                        logger.info('Reached last page or no next button found.')
                except Exception as e:
                    logger.info(f'Could not find next page button: {str(e)}')
                page_num += 1

        except Exception as e:
            logger.error(f'Error extracting details: {e}')
            logger.error(f'Stack trace: {traceback.format_exc()}')

        # Save with user-specified path
        with open(args.output, 'w', encoding='utf-8') as fw:
            json.dump({
                'total_jobs': len(jobs_data),
                'job_data': jobs_data
            }, fw, ensure_ascii=False, indent=2)

        ## Don't close browser for debug purpose
        # listener = keyboard.Listener(on_press=on_press)
        # listener.start()
        # listener.join() # block
        # logger.info('End session.')


if __name__ == '__main__':
    main()
