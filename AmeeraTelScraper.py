from tkinter import *
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import threading
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, ElementNotInteractableException
from selenium.webdriver.common.action_chains import ActionChains
import pandas as pd
import time
import json
from datetime import datetime
import re
import os
from urllib.parse import quote_plus, unquote
import requests
from bs4 import BeautifulSoup
SENTENCE_TRANSFORMERS_AVAILABLE = False  # Default value

try:
    # Only try importing if we need the real implementation
    import_needed = False  # Set to True only if actually used in code
    if import_needed:
        try:
            from sentence_transformers import SentenceTransformer as RealSentenceTransformer
            SentenceTransformer = RealSentenceTransformer
            SENTENCE_TRANSFORMERS_AVAILABLE = True
            print("Successfully imported sentence-transformers")
        except ImportError:
            print("Warning: sentence-transformers not available")
            print("AI features will be disabled.")
except Exception as e:
    print(f"Warning: sentence-transformers not available: {str(e)}")
    print("AI features will be disabled.")

def verify_business_info(business_name, address, phone):
    """
    Enhanced verification with better timeout handling and retries
    """
    try:
        # Add requests session with retry configuration
        session = requests.Session()
        retries = requests.adapters.Retry(
            total=3,
            backoff_factor=0.5,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"]
        )
        session.mount('https://', requests.adapters.HTTPAdapter(max_retries=retries))
        
        # Update search engine list with more reliable sources
        search_engines = [
            {
                'name': 'google',
                'url': 'https://www.google.com/search?q={query}',
                'selectors': {
                    'results': 'div.g',
                    'title': 'h3',
                    'snippet': 'div.IsZvec'
                }
            },
            {
                'name': 'bing',
                'url': 'https://www.bing.com/search?q={query}',
                'selectors': {
                    'results': 'li.b_algo',
                    'title': 'h2',
                    'snippet': 'div.b_caption'
                }
            }
        ]  # Removed ecosia and other engines causing 403 errors

        # Add common headers
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept-Language': 'en-US,en;q=0.9',
            'Referer': 'https://www.google.com/',
            'DNT': '1'
        }

        # Add timeout and size limits
        max_timeout = 20  # seconds
        max_results = 3   # Only check first 3 results
        
        # List of search engines to try in order
        search_engines = [
            {
                'name': 'bing',
                'url': 'https://www.bing.com/search?q={query}',
                'selectors': {
                    'results': 'li.b_algo',
                    'title': 'h2',
                    'snippet': 'div.b_caption'
                }
            },
            {
                'name': 'duckduckgo',
                'url': 'https://html.duckduckgo.com/html/?q={query}',
                'selectors': {
                    'results': 'div.result',
                    'title': 'h2.result__title',
                    'snippet': 'a.result__snippet'
                }
            },
            {
                'name': 'yandex',
                'url': 'https://yandex.com/search/?text={query}',
                'selectors': {
                    'results': 'div.serp-item',
                    'title': 'div.organic__url-text',
                    'snippet': 'div.text-container'
                }
            },
            {
                'name': 'yahoo',
                'url': 'https://search.yahoo.com/search?p={query}',
                'selectors': {
                    'results': 'div.algo',
                    'title': 'h3.title',
                    'snippet': 'div.compText'
                }
            }
        ]

        # Rotating list of user agents
        user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:89.0) Gecko/20100101 Firefox/89.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.1.1 Safari/605.1.15',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/91.0.864.59',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        ]

        verification_results = {
            'exists': False,
            'confidence_score': 0,
            'matching_sources': 0,
            'details': [],
            'search_engine_used': None,
            'verification_attempts': 0
        }

        query = f"{business_name} {address} {phone}"
        
        # Initialize backoff parameters
        base_delay = 2  # Start with 2 seconds delay
        max_retries = 3
        current_retry = 0
        
        # Try each search engine until successful
        for engine in search_engines:
            if current_retry >= max_retries:
                break
                
            try:
                # Rotate user agents
                headers = {
                    'User-Agent': random.choice(user_agents),
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.5',
                    'Accept-Encoding': 'gzip, deflate, br',
                    'Connection': 'keep-alive',
                    'Upgrade-Insecure-Requests': '1',
                    'Cache-Control': 'max-age=0',
                    'DNT': '1'  # Do Not Track header
                }

                # Add random delay between requests (2-5 seconds)
                time.sleep(random.uniform(2, 5))

                search_url = engine['url'].format(query=quote_plus(query))
                verification_results['verification_attempts'] += 1
                
                response = session.get(
                    search_url, 
                    headers=headers, 
                    timeout=(3.05, max_timeout),  # Connect and read timeouts
                    allow_redirects=True
                )
                
                # Add response size limit
                if len(response.content) > 5 * 1024 * 1024:  # 5MB
                    raise Exception("Response too large")
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, 'html.parser')
                    results = soup.select(engine['selectors']['results'])

                    if results:
                        verification_results['search_engine_used'] = engine['name']
                        
                        for result in results[:5]:  # Look at first 5 results
                            try:
                                title = result.select_one(engine['selectors']['title'])
                                snippet = result.select_one(engine['selectors']['snippet'])

                                if title and (title.text or title.get_text()):
                                    text = f"{title.get_text()} {snippet.get_text() if snippet else ''}".lower()

                                    # Enhanced matching logic
                                    business_words = set(business_name.lower().split())
                                    text_words = set(text.split())
                                    word_match_ratio = len(business_words.intersection(text_words)) / len(business_words)

                                    if word_match_ratio > 0.5:  # If more than 50% of business name words match
                                        verification_results['matching_sources'] += 1
                                        
                                        # Check address components with fuzzy matching
                                        address_parts = address.lower().split()
                                        address_match_count = sum(1 for part in address_parts if part in text)
                                        address_match_ratio = address_match_count / len(address_parts)
                                        if address_match_ratio > 0.5:
                                            verification_results['confidence_score'] += 1

                                        # Check phone with multiple format variations
                                        phone_clean = ''.join(filter(str.isdigit, phone))
                                        text_digits = ''.join(filter(str.isdigit, text))
                                        if phone_clean in text_digits:
                                            verification_results['confidence_score'] += 1

                                        verification_results['details'].append({
                                            'source': engine['name'],
                                            'matched': True,
                                            'match_ratio': word_match_ratio,
                                            'address_match_ratio': address_match_ratio
                                        })

                            except Exception as e:
                                print(f"Error processing search result from {engine['name']}: {str(e)}")
                                continue

                        # If we found matches, calculate confidence and potentially break
                        if verification_results['matching_sources'] > 0:
                            verification_results['exists'] = True
                            max_confidence = verification_results['matching_sources'] * 2
                            verification_results['confidence_score'] = (verification_results['confidence_score'] / max_confidence) * 100
                            
                            # If we have high confidence, no need to try more engines
                            if verification_results['confidence_score'] >= 70:
                                break

                elif response.status_code == 429:  # Too Many Requests
                    delay = base_delay * (2 ** current_retry)
                    print(f"Rate limited by {engine['name']}. Waiting {delay} seconds before trying next engine...")
                    time.sleep(delay)
                    current_retry += 1
                    continue
                else:
                    print(f"Unexpected status code from {engine['name']}: {response.status_code}")
                    current_retry += 1
                    continue

            except requests.exceptions.RequestException as e:
                print(f"Request error with {engine['name']}: {str(e)}")
                current_retry += 1
                continue
            except Exception as e:
                print(f"Error with search engine {engine['name']}: {str(e)}")
                current_retry += 1
                continue

            # Add small delay between engines if we need to try another
            time.sleep(random.uniform(1, 3))

        return verification_results

    except requests.exceptions.RequestException as e:
        print(f"Network error: {str(e)}")
        return None
    except Exception as e:
        print(f"Verification error: {str(e)}")
        return None

class CitysearchScraper:
    def __init__(self, keywords=None, services=None, locations=None, headless=False):
        self.keywords = keywords or []
        self.stop_flag = False  # Add stop flag
        chrome_options = Options()
        chrome_options.add_argument("--start-maximized")
        chrome_options.add_argument("--disable-notifications")
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        
        # Add headless mode if enabled
        if headless:
            chrome_options.add_argument("--headless")
            chrome_options.add_argument("--disable-gpu")
        
        self.driver = webdriver.Chrome(options=chrome_options)
        self.base_url = "https://www.citysearch.com/"
        self.completed_businesses = set()
        self.data = []
        self.wait = WebDriverWait(self.driver, 20)
        
        # Use provided keywords or default
        self.keywords_filter = keywords if keywords else ["Machine Shops", "CNC Manufacturing", "Tool Die", "Tool & Die", "Metal Fabrication", "Precision Engineering", "Metal Stamping", "Metal Casting", "Metal Forging", "Metal Welding", "Metal Cutting", "Metal Finishing", "Metal Coating", "Metal Polishing", "Metal Grinding", "Metal Drilling", "Metal Milling", "Metal Turning", "Metal Bending", "Metal Rolling", "Metal Extrusion", "Metal Pressing", "Metal Shearing", "Metal Punching", "Metal Engraving", "Metal Etching", "Metal Anodizing", "Metal Heat Treating", "Metal Hardening", "Metal Tempering", "Metal Alloys", "Stainless Steel", "Aluminum", "Brass", "Copper", "Bronze", "Titanium", "Iron", "Steel", "Sheet Metal", "Metal Tubing", "Metal Pipes", "Metal Bars", "Metal Rods", "Metal Plates", "Metal Sheets", "Metal Components", "Metal Parts", "Metal Assemblies", "Metal Structures", "Metal Products", "Metal Tools", "Metal Equipment", "Metal Machinery", "Metal Supplies", "Metal Services", "Metal Repair", "Metal Maintenance", "Metal Restoration", "Metal Recycling", "Metal Testing", "Metal Inspection", "Metal Quality Control", "Metal Prototyping", "Metal Design", "Metal Engineering", "Metal Consulting", "Metal Solutions", "Metal Innovations", "Metal Technology", "Metal Automation", "Metal Robotics", "Metal 3D Printing", "Metal Additive Manufacturing", "Metal Laser Cutting", "Metal Waterjet Cutting", "Metal Plasma Cutting", "Metal CNC Machining", "Metal EDM Machining", "Metal Wire EDM", "Metal Powder Coating", "Metal Galvanizing", "Metal Electroplating", "Metal Surface Treatment", "Metal Corrosion Protection", "Metal Rust Prevention", "Metal Fabricators", "Metal Manufacturers", "Metal Suppliers", "Metal Distributors", "Metal Wholesalers", "Metal Retailers", "Metal Exporters", "Metal Importers", "Metal Traders", "Metal Brokers", "Metal Consultants", "Metal Contractors", "Metal Installers", "Metal Technicians", "Metal Specialists", "Metal Experts", "Metal Professionals", "Metal Artisans", "Metal Craftsmen", "Metal Workers", "Metal Laborers", "Metal Operators", "Metal Engineers", "Metal Designers", "Metal Architects", "Metal Artists", "Metal Sculptors", "Metal Jewelers", "Metal Blacksmiths", "Metal Welders", "Metal Cutters", "Metal Grinders", "Metal Polishers", "Metal Finishers", "Metal Coaters", "Metal Anodizers", "Metal Heat Treaters", "Metal Testers", "Metal Inspectors", "Metal Quality Controllers", "Metal Prototypers", "Metal Researchers", "Metal Developers", "Metal Innovators", "Metal Technologists", "Metal Automation Specialists", "Metal Robotics Engineers", "Metal 3D Printing Experts", "Metal Additive Manufacturing Specialists", "Metal Laser Cutting Operators", "Metal Waterjet Cutting Operators", "Metal Plasma Cutting Operators", "Metal CNC Machining Operators", "Metal EDM Machining Operators", "Metal Wire EDM Operators", "Metal Powder Coating Technicians", "Metal Galvanizing Technicians", "Metal Electroplating Technicians", "Metal Surface Treatment Specialists", "Metal Corrosion Protection Experts", "Metal Rust Prevention Specialists"]
        
        # Dictionary mapping states to their ZIP code prefixes
        self.state_zip_prefixes = {
            'AK': ['995', '996', '997', '998', '999'],
            'AL': ['350', '351', '352', '353', '354', '355', '356', '357', '358', '359', '360', '361', '362', '363', '364', '365', '366', '367', '368', '369'],
            'AR': ['716', '717', '718', '719', '720', '721', '722', '723', '724', '725', '726', '727', '728', '729'],
            'AZ': ['850', '851', '852', '853', '854', '855', '856', '857', '858', '859', '860', '861', '862', '863', '864', '865'],
            'CA': ['900', '901', '902', '903', '904', '905', '906', '907', '908', '909', '910', '911', '912', '913', '914', '915', '916', '917', '918', '919', '920', '921', '922', '923', '924', '925', '926', '927', '928', '929', '930', '931', '932', '933', '934', '935', '936', '937', '938', '939', '940', '941', '942', '943', '944', '945', '946', '947', '948', '949', '950', '951', '952', '953', '954', '955', '956', '957', '958', '959', '960', '961'],
            'CO': ['800', '801', '802', '803', '804', '805', '806', '807', '808', '809', '810', '811', '812', '813', '814', '815', '816'],
            'CT': ['060', '061', '062', '063', '064', '065', '066', '067', '068', '069'],
            'DC': ['200', '202', '203', '204', '205'],
            'DE': ['197', '198', '199'],
            'FL': ['320', '321', '322', '323', '324', '325', '326', '327', '328', '329', '330', '331', '332', '333', '334', '335', '336', '337', '338', '339', '340', '341', '342', '343', '344', '345', '346', '347'],
            'GA': ['300', '301', '302', '303', '304', '305', '306', '307', '308', '309', '310', '311', '312', '313', '314', '315', '316', '317', '318', '319', '398', '399'],
            'HI': ['967', '968'],
            'IA': ['500', '501', '502', '503', '504', '505', '506', '507', '508', '509', '510', '511', '512', '513', '514', '515', '516', '517', '518', '519', '520', '521', '522', '523', '524', '525', '526', '527', '528'],
            'ID': ['832', '833', '834', '835', '836', '837', '838'],
            'IL': ['600', '601', '602', '603', '604', '605', '606', '607', '608', '609', '610', '611', '612', '613', '614', '615', '616', '617', '618', '619', '620', '621', '622', '623', '624', '625', '626', '627', '628', '629'],
            'IN': ['460', '461', '462', '463', '464', '465', '466', '467', '468', '469', '470', '471', '472', '473', '474', '475', '476', '477', '478', '479'],
            'KS': ['660', '661', '662', '663', '664', '665', '666', '667', '668', '669', '670', '671', '672', '673', '674', '675', '676', '677', '678', '679'],
            'KY': ['400', '401', '402', '403', '404', '405', '406', '407', '408', '409', '410', '411', '412', '413', '414', '415', '416', '417', '418', '419', '420', '421', '422', '423', '424', '425', '426', '427'],
            'LA': ['700', '701', '702', '703', '704', '705', '706', '707', '708', '709', '710', '711', '712', '713', '714', '715'],
            'MA': ['010', '011', '012', '013', '014', '015', '016', '017', '018', '019', '020', '021', '022', '023', '024', '025', '026', '027'],
            'MD': ['206', '207', '208', '209', '210', '211', '212', '213', '214', '215', '216', '217', '218', '219'],
            'ME': ['039', '040', '041', '042', '043', '044', '045', '046', '047', '048', '049'],
            'MI': ['480', '481', '482', '483', '484', '485', '486', '487', '488', '489', '490', '491', '492', '493', '494', '495', '496', '497', '498', '499'],
            'MN': ['550', '551', '552', '553', '554', '555', '556', '557', '558', '559', '560', '561', '562', '563', '564', '565', '566', '567'],
            'MO': ['630', '631', '632', '633', '634', '635', '636', '637', '638', '639', '640', '641', '642', '643', '644', '645', '646', '647', '648', '649', '650', '651', '652', '653', '654', '655', '656', '657', '658'],
            'MS': ['386', '387', '388', '389', '390', '391', '392', '393', '394', '395', '396', '397'],
            'MT': ['590', '591', '592', '593', '594', '595', '596', '597', '598', '599'],
            'NC': ['270', '271', '272', '273', '274', '275', '276', '277', '278', '279', '280', '281', '282', '283', '284', '285', '286', '287', '288', '289'],
            'ND': ['580', '581', '582', '583', '584', '585', '586', '587', '588'],
            'NE': ['680', '681', '682', '683', '684', '685', '686', '687', '688', '689', '690', '691', '692', '693'],
            'NH': ['030', '031', '032', '033', '034', '035', '036', '037', '038'],
            'NJ': ['070', '071', '072', '073', '074', '075', '076', '077', '078', '079', '080', '081', '082', '083', '084', '085', '086', '087', '088', '089'],
            'NM': ['870', '871', '872', '873', '874', '875', '876', '877', '878', '879', '880', '881', '882', '883', '884'],
            'NV': ['890', '891', '893', '894', '895', '897', '898'],
            'NY': ['100', '101', '102', '103', '104', '105', '106', '107', '108', '109', '110', '111', '112', '113', '114', '115', '116', '117', '118', '119', '120', '121', '122', '123', '124', '125', '126', '127', '128', '129', '130', '131', '132', '133', '134', '135', '136', '137', '138', '139', '140', '141', '142', '143', '144', '145', '146', '147', '148', '149'],
            'OH': ['430', '431', '432', '433', '434', '435', '436', '437', '438', '439', '440', '441', '442', '443', '444', '445', '446', '447', '448', '449', '450', '451', '452', '453', '454', '455', '456', '457', '458'],
            'OK': ['730', '731', '732', '733', '734', '735', '736', '737', '738', '739', '740', '741', '742', '743', '744', '745', '746', '747', '748', '749'],
            'OR': ['970', '971', '972', '973', '974', '975', '976', '977', '978', '979'],
            'PA': ['150', '151', '152', '153', '154', '155', '156', '157', '158', '159', '160', '161', '162', '163', '164', '165', '166', '167', '168', '169', '170', '171', '172', '173', '174', '175', '176', '177', '178', '179', '180', '181', '182', '183', '184', '185', '186', '187', '188', '189', '190', '191', '192', '193', '194', '195', '196'],
            'RI': ['028', '029'],
            'SC': ['290', '291', '292', '293', '294', '295', '296', '297', '298', '299'],
            'SD': ['570', '571', '572', '573', '574', '575', '576', '577'],
            'TN': ['370', '371', '372', '373', '374', '375', '376', '377', '378', '379', '380', '381', '382', '383', '384', '385'],
            'TX': ['750', '751', '752', '753', '754', '755', '756', '757', '758', '759', '760', '761', '762', '763', '764', '765', '766', '767', '768', '769', '770', '771', '772', '773', '774', '775', '776', '777', '778', '779', '780', '781', '782', '783', '784', '785', '786', '787', '788', '789', '790', '791', '792', '793', '794', '795', '796', '797', '798', '799'],
            'UT': ['840', '841', '842', '843', '844', '845', '846', '847'],
            'VA': ['201', '220', '221', '222', '223', '224', '225', '226', '227', '228', '229', '230', '231', '232', '233', '234', '235', '236', '237', '238', '239', '240', '241', '242', '243', '244', '245', '246'],
            'VT': ['050', '051', '052', '053', '054', '055', '056', '057', '058', '059'],
            'WA': ['980', '981', '982', '983', '984', '985', '986', '988', '989', '990', '991', '992', '993', '994'],
            'WI': ['530', '531', '532', '533', '534', '535', '536', '537', '538', '539', '540', '541', '542', '543', '544', '545', '546', '547', '548', '549'],
            'WV': ['247', '248', '249', '250', '251', '252', '253', '254', '255', '256', '257', '258', '259', '260', '261', '262', '263', '264', '265', '266', '267', '268'],
            'WY': ['820', '821', '822', '823', '824', '825', '826', '827', '828', '829', '830', '831']
        }
        
        # Create base data directory
        os.makedirs("data", exist_ok=True)
        
        # State mappings for abbreviations and full names
        self.state_mapping = {
            'AK': 'Alaska',
            'AL': 'Alabama',
            'AR': 'Arkansas',
            'AZ': 'Arizona',
            'CA': 'California',
            'CO': 'Colorado',
            'CT': 'Connecticut',
            'DC': 'District of Columbia',
            'DE': 'Delaware',
            'FL': 'Florida',
            'GA': 'Georgia',
            'HI': 'Hawaii',
            'IA': 'Iowa',
            'ID': 'Idaho',
            'IL': 'Illinois',
            'IN': 'Indiana',
            'KS': 'Kansas',
            'KY': 'Kentucky',
            'LA': 'Louisiana',
            'MA': 'Massachusetts',
            'MD': 'Maryland',
            'ME': 'Maine',
            'MI': 'Michigan',
            'MN': 'Minnesota',
            'MO': 'Missouri',
            'MS': 'Mississippi',
            'MT': 'Montana',
            'NC': 'North Carolina',
            'ND': 'North Dakota',
            'NE': 'Nebraska',
            'NH': 'New Hampshire',
            'NJ': 'New Jersey',
            'NM': 'New Mexico',
            'NV': 'Nevada',
            'NY': 'New York',
            'OH': 'Ohio',
            'OK': 'Oklahoma',
            'OR': 'Oregon',
            'PA': 'Pennsylvania',
            'RI': 'Rhode Island',
            'SC': 'South Carolina',
            'SD': 'South Dakota',
            'TN': 'Tennessee',
            'TX': 'Texas',
            'UT': 'Utah',
            'VA': 'Virginia',
            'VT': 'Vermont',
            'WA': 'Washington',
            'WI': 'Wisconsin',
            'WV': 'West Virginia',
            'WY': 'Wyoming'
        }
        
        # Define state to timezone mapping
        self.state_to_timezone = {
            # Eastern Time Zone
            'CT': 'Eastern', 'DE': 'Eastern', 'FL': 'Eastern', 'GA': 'Eastern',
            'IN': 'Eastern', 'KY': 'Eastern', 'MA': 'Eastern', 'MD': 'Eastern',
            'ME': 'Eastern', 'MI': 'Eastern', 'NC': 'Eastern', 'NH': 'Eastern',
            'NJ': 'Eastern', 'NY': 'Eastern', 'OH': 'Eastern', 'PA': 'Eastern',
            'RI': 'Eastern', 'SC': 'Eastern', 'TN': 'Eastern', 'VA': 'Eastern',
            'VT': 'Eastern', 'WV': 'Eastern', 'DC': 'Eastern',
            
            # Central Time Zone
            'AL': 'Central', 'AR': 'Central', 'IA': 'Central', 'IL': 'Central',
            'KS': 'Central', 'LA': 'Central', 'MN': 'Central', 'MO': 'Central',
            'MS': 'Central', 'ND': 'Central', 'NE': 'Central', 'OK': 'Central',
            'SD': 'Central', 'TX': 'Central', 'WI': 'Central',
            
            # Mountain Time Zone
            'CO': 'Mountain', 'ID': 'Mountain', 'MT': 'Mountain', 'NM': 'Mountain',
            'UT': 'Mountain', 'WY': 'Mountain', 'AZ': 'Mountain',
            
            # Pacific Time Zone
            'CA': 'Pacific', 'NV': 'Pacific', 'OR': 'Pacific', 'WA': 'Pacific',
            
            # Alaska Time Zone
            'AK': 'Alaska',
            
            # Hawaii-Aleutian Time Zone
            'HI': 'Hawaii'
        }
        
    def get_state_from_location(self, location):
        """Extract state abbreviation from location string"""
        state_mapping = {
            'AK': 'Alaska',
            'AL': 'Alabama',
            'AR': 'Arkansas',
            'AZ': 'Arizona',
            'CA': 'California',
            'CO': 'Colorado',
            'CT': 'Connecticut',
            'DC': 'District of Columbia',
            'DE': 'Delaware',
            'FL': 'Florida',
            'GA': 'Georgia',
            'HI': 'Hawaii',
            'IA': 'Iowa',
            'ID': 'Idaho',
            'IL': 'Illinois',
            'IN': 'Indiana',
            'KS': 'Kansas',
            'KY': 'Kentucky',
            'LA': 'Louisiana',
            'MA': 'Massachusetts',
            'MD': 'Maryland',
            'ME': 'Maine',
            'MI': 'Michigan',
            'MN': 'Minnesota',
            'MO': 'Missouri',
            'MS': 'Mississippi',
            'MT': 'Montana',
            'NC': 'North Carolina',
            'ND': 'North Dakota',
            'NE': 'Nebraska',
            'NH': 'New Hampshire',
            'NJ': 'New Jersey',
            'NM': 'New Mexico',
            'NV': 'Nevada',
            'NY': 'New York',
            'OH': 'Ohio',
            'OK': 'Oklahoma',
            'OR': 'Oregon',
            'PA': 'Pennsylvania',
            'RI': 'Rhode Island',
            'SC': 'South Carolina',
            'SD': 'South Dakota',
            'TN': 'Tennessee',
            'TX': 'Texas',
            'UT': 'Utah',
            'VA': 'Virginia',
            'VT': 'Vermont',
            'WA': 'Washington',
            'WI': 'Wisconsin',
            'WV': 'West Virginia',
            'WY': 'Wyoming'
        }
        
        # First try to find state abbreviation
        match = re.search(r',\s*([A-Z]{2})\s*$', location)
        if match:
            state_abbr = match.group(1)
            return state_abbr if state_abbr in state_mapping else None
            
        # Then try to find full state name
        for abbr, full_name in state_mapping.items():
            if full_name.upper() in location.upper():
                return abbr
        return None
        
    def validate_zip_code(self, zip_code, state):
        """Validate if ZIP code belongs to the given state"""
        if not zip_code or zip_code == "N/A" or state not in self.state_zip_prefixes:
            return False
            
        # Check if ZIP code starts with any of the state's valid prefixes
        return any(zip_code.startswith(prefix) for prefix in self.state_zip_prefixes[state])
        
    def save_progress(self):
        """Save scraped data and completed businesses to files"""
        if self.data:  # Only save if we have data
            df = pd.DataFrame(self.data)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Group data by state and save individual files
            for state, group in df.groupby("State"):
                if state == "N/A":
                    continue
                    
                # Create state directory
                state_dir = f"data/{state}"
                os.makedirs(state_dir, exist_ok=True)
                
                # Save state-specific file
                filename = f"{state_dir}/citysearch_{state}_{timestamp}.xlsx"
                
                # Ensure left alignment
                with pd.ExcelWriter(filename, engine='openpyxl') as writer:
                    group.to_excel(writer, index=False)
                    worksheet = writer.sheets['Sheet1']
                    for col in worksheet.columns:
                        worksheet.column_dimensions[col[0].column_letter].alignment = openpyxl.styles.Alignment(horizontal='center')
                        for cell in col:
                            cell.alignment = openpyxl.styles.Alignment(horizontal='center')
                
                print(f"Data saved to {filename}")
                
                # Check if we have 10 files to merge for this state
                excel_files = [f for f in os.listdir(state_dir) if f.startswith("citysearch_") and f.endswith(".xlsx")]
                if len(excel_files) >= 10:
                    self.merge_excel_files(state)
            
        if self.completed_businesses:
            with open("data/completed_businesses.json", "w") as f:
                json.dump(list(self.completed_businesses), f)
                print("Progress saved to data/completed_businesses.json")
            
    def merge_excel_files(self, state):
        """Merge all Excel files for a specific state and save merged data in main data folder"""
        try:
            state_dir = f"data/{state}"
            
            # Define standard column order and mappings
            standard_columns = ['Phone', 'Company Name', 'Address', 'City', 'State', 'ZIP Code']
            column_mappings = {
                'Business Name': 'Company Name',
                'CompanyName': 'Company Name',
                'Name': 'Company Name'
            }
            
            # Get all Excel files for this state
            excel_files = [f for f in os.listdir(state_dir) if f.endswith('.xlsx')]
            if not excel_files:
                return
            
            # Read and combine all Excel files
            all_data = []
            for file in excel_files:
                file_path = os.path.join(state_dir, file)
                df = pd.read_excel(file_path)
                
                # Rename columns according to mapping
                for old_col, new_col in column_mappings.items():
                    if old_col in df.columns:
                        df = df.rename(columns={old_col: new_col})
                
                # Ensure each dataframe has the correct column order
                for col in standard_columns:
                    if col not in df.columns:
                        df[col] = None
                
                # Clean the data
                df = df.fillna('')  # Replace NaN with empty string
                df = df.replace('N/A', '')  # Replace N/A with empty string
                
                # Ensure we have the correct columns in the correct order
                df = df[standard_columns]
                
                all_data.append(df)
            
            if all_data:
                # Combine all dataframes
                combined_df = pd.concat(all_data, ignore_index=True)
                
                # Remove duplicates based on all columns except State
                combined_df = combined_df.drop_duplicates(subset=['Phone', 'Company Name', 'Address', 'City', 'ZIP Code'], keep='last')
                
                # Sort by Company Name and Phone
                combined_df = combined_df.sort_values(['Company Name', 'Phone'])
                
                # Save merged file with center alignment
                merged_file = f"data/{state}_merged_data.xlsx"
                with pd.ExcelWriter(merged_file, engine='openpyxl') as writer:
                    combined_df.to_excel(writer, index=False)
                    worksheet = writer.sheets['Sheet1']
                    self.apply_center_alignment(worksheet)
                
                print(f"Merged data saved to {merged_file}")

                # Verify merged file was created successfully before deleting
                if os.path.exists(merged_file):
                    print("Verifying merged file integrity...")
                    try:
                        # Test reading the merged file
                        test_df = pd.read_excel(merged_file)
                        if not test_df.empty:
                            print("Merge verification successful - deleting source files")
                            # Delete only the individual source files in state directory
                            for file in excel_files:
                                try:
                                    file_path = os.path.join(state_dir, file)
                                    if os.path.exists(file_path) and file_path != merged_file:  # Ensure we don't delete merged file
                                        os.remove(file_path)
                                        print(f"Deleted source file: {file}")
                                    else:
                                        print(f"Skipping deletion of merged file: {file}")
                                except Exception as e:
                                    print(f"Error deleting {file}: {str(e)}")
                        else:
                            print("Warning: Merged file is empty - keeping all files")
                    except Exception as e:
                        print(f"Error verifying merged file - keeping all files: {str(e)}")
                else:
                    print("Error: Merged file not created - keeping all files")
            
        except Exception as e:
            print(f"Error merging Excel files for {state}: {str(e)}")

    def apply_center_alignment(self, worksheet):
        """Apply center alignment to all cells in a worksheet"""
        from openpyxl.styles import Alignment
        
        # Create center alignment style
        center_alignment = Alignment(horizontal='center', vertical='center')
        
        # Apply to all cells
        for row in worksheet.iter_rows():
            for cell in row:
                cell.alignment = center_alignment
                
    def load_progress(self):
        """Load previously completed businesses"""
        try:
            with open("data/completed_businesses.json", "r") as f:
                self.completed_businesses = set(json.load(f))
                print(f"Loaded {len(self.completed_businesses)} previously processed businesses")
        except FileNotFoundError:
            print("No previous progress found, starting fresh")
            self.completed_businesses = set()
            
    def wait_for_page_load(self):
        """Wait for page to be fully loaded"""
        try:
            self.wait.until(lambda driver: driver.execute_script('return document.readyState') == 'complete')
            time.sleep(2)  # Additional wait for dynamic content
        except:
            print("Page load timeout")
            
    def wait_and_find_element(self, by, value, timeout=20, condition="presence"):
        """Wait for and find an element with multiple conditions"""
        try:
            if condition == "presence":
                element = WebDriverWait(self.driver, timeout).until(
                    EC.presence_of_element_located((by, value))
                )
            elif condition == "clickable":
                element = WebDriverWait(self.driver, timeout).until(
                    EC.element_to_be_clickable((by, value))
                )
            elif condition == "visible":
                element = WebDriverWait(self.driver, timeout).until(
                    EC.visibility_of_element_located((by, value))
                )
            
            # Ensure element is in viewport
            self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", element)
            time.sleep(1)
            
            return element
        except Exception as e:
            print(f"Error finding element {value}: {str(e)}")
            return None
            
    def highlight_element(self, element, duration=2):
        """Highlight an element on the page"""
        original_style = element.get_attribute('style')
        # Add a red border and yellow background
        self.driver.execute_script("""
            arguments[0].setAttribute('style', arguments[1]);
        """, element, "border: 3px solid red; background: yellow;")
        time.sleep(duration)
        # Restore original style
        self.driver.execute_script("""
            arguments[0].setAttribute('style', arguments[1]);
        """, element, original_style)

    def search_businesses(self, service, location):
        """Perform search for given service and location"""
        print(f"Navigating to {self.base_url}")
        self.driver.get(self.base_url)
        self.wait_for_page_load()
        
        print("Looking for search inputs...")
        time.sleep(3)  # Short wait for initial load
        
        try:
            # Try to find service input by multiple methods
            service_input = None
            service_selectors = [
                "input[placeholder*='Search for' i]",
                "input[placeholder*='What are you looking for?' i]",
                "input[placeholder*='what' i]",
                "input[type='text']:first-of-type",
                "input.search-input",
                "input.search-what",
                "input"
            ]
            
            for selector in service_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements:
                        if element.is_displayed():
                            print(f"Found potential service input with selector: {selector}")
                            self.highlight_element(element, 1)  # Highlight briefly
                            service_input = element
                            break
                    if service_input:
                        break
                except Exception as e:
                    print(f"Error with selector {selector}: {str(e)}")
                    continue
            
            if not service_input:
                raise Exception("Could not find service input")
            
            print("Found service input")
            service_input.click()
            time.sleep(1)
            # Use Ctrl+A and Backspace to clear
            service_input.send_keys(Keys.CONTROL + "a")  # Select all
            time.sleep(0.5)
            service_input.send_keys(Keys.BACK_SPACE)     # Delete selection
            time.sleep(0.5)
            service_input.send_keys(service)
            print(f"Entered service: {service}")
            time.sleep(2)
            # Press Enter after service input
            service_input.send_keys(Keys.RETURN)
            print("Pressed Enter after service input")
            time.sleep(2)  # Wait for suggestions to appear
            
            # Try to find location input
            location_input = None
            location_selectors = [
                "input[placeholder*='Location' i]",
                "input[placeholder*='Where?' i]",
                "input[placeholder*='where' i]",
                "input[type='text']:not(:first-of-type)",
                "input.search-where",
                "input:not([value='" + service + "'])"
            ]
            
            for selector in location_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements:
                        if element.is_displayed() and element != service_input:
                            print(f"Found potential location input with selector: {selector}")
                            self.highlight_element(element, 1)  # Highlight briefly
                            location_input = element
                            break
                    if location_input:
                        break
                except Exception as e:
                    print(f"Error with selector {selector}: {str(e)}")
                    continue
            
            if not location_input:
                raise Exception("Could not find location input")
            
            print("Found location input")
            location_input.click()
            time.sleep(1)
            # Use Ctrl+A and Backspace to clear
            location_input.send_keys(Keys.CONTROL + "a")  # Select all
            time.sleep(0.5)
            location_input.send_keys(Keys.BACK_SPACE)     # Delete selection
            time.sleep(0.5)
            location_input.send_keys(location)
            print(f"Entered location: {location}")
            time.sleep(2)
            # Press Enter after location input
            location_input.send_keys(Keys.RETURN)
            print("Pressed Enter after location input")
            time.sleep(2)  # Wait for suggestions to appear
            
            # Try to find and click search button
            search_button = None
            button_selectors = [
                "button[type='submit']",
                "button.search-button",
                "button.button-trigger",
                "button:has(i.fa-search)",
                "button.search-submit",
                "button"
            ]
            
            for selector in button_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements:
                        if element.is_displayed():
                            print(f"Found potential search button with selector: {selector}")
                            self.highlight_element(element, 1)  # Highlight briefly
                            search_button = element
                            break
                    if search_button:
                        break
                except Exception as e:
                    print(f"Error with selector {selector}: {str(e)}")
                    continue
            
            if search_button:
                print("Found search button")
                search_button.click()
            else:
                print("Could not find search button, trying final Enter key")
                location_input.send_keys(Keys.RETURN)
            
            # Wait for results page to load
            time.sleep(5)
            
            # Check for "Loading..." text
            loading_attempts = 0
            max_loading_attempts = 5
            while loading_attempts < max_loading_attempts:
                try:
                    loading_elements = self.driver.find_elements(By.XPATH, "//*[contains(text(), 'Loading...')]")
                    if loading_elements:
                        print("Results are still loading, waiting...")
                        time.sleep(3)
                        loading_attempts += 1
                    else:
                        break
                except:
                    break
            
            if loading_attempts >= max_loading_attempts:
                print("Results took too long to load, trying again")
                return False

            # Verify we're on results page
            current_url = self.driver.current_url
            print(f"Current URL: {current_url}")
            
            if "search" in current_url.lower() or service.lower() in current_url.lower():
                print("Successfully navigated to results page")
                return True
            else:
                print("Search may have failed - URL doesn't contain expected terms")
                return False
                
        except Exception as e:
            print(f"Error during search: {str(e)}")
            return False
            
    def scroll_results(self):
        """Scroll through results page to load all entries"""
        print("Scrolling through results...")
        last_height = self.driver.execute_script("return document.body.scrollHeight")
        scroll_attempts = 0
        max_attempts = 10
        
        while scroll_attempts < max_attempts:
            # Scroll down
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(3)
            
            # Calculate new scroll height
            new_height = self.driver.execute_script("return document.body.scrollHeight")
            
            # Check if we've reached the bottom
            if new_height == last_height:
                print("Reached bottom of page")
                break
                
            last_height = new_height
            scroll_attempts += 1
            
            # Check for "Discover so much more" section
            try:
                discover_more = self.driver.find_element(By.XPATH, "//div[contains(text(), 'Discover so much more')]")
                if discover_more.is_displayed():
                    print("Reached 'Discover so much more' section")
                    break
            except NoSuchElementException:
                continue
                
    def find_business_listings(self, current_location):
        """Find all business listings on the current page"""
        print("Looking for business listings...")
        
        # Get state from current location
        state = self.get_state_from_location(current_location)
        if not state:
            print(f"Could not determine state from location: {current_location}")
            return []
            
        # Get state full name
        state_name = self.state_mapping.get(state)
        if not state_name:
            print(f"Could not find full name for state: {state}")
            return []
            
        print(f"Searching for businesses in {state} ({state_name})")
        
        # Based on the actual page structure, business listings are simple text elements
        # with an address on the next line
        businesses = []
        
        try:
            # Look for business names that are followed by addresses with state abbreviation
            state_pattern = f", {state}"
            listings = self.driver.find_elements(By.XPATH, f"//div[contains(text(), '{state_pattern}')]/..")
            if listings:
                print(f"Found {len(listings)} businesses using state abbreviation pattern")
                businesses.extend(listings)
        except Exception as e:
            print(f"Error finding by state abbreviation pattern: {str(e)}")
            
        try:
            # Look for business names that are followed by addresses with full state name
            state_pattern = f", {state_name}"
            listings = self.driver.find_elements(By.XPATH, f"//div[contains(text(), '{state_pattern}')]/..")
            if listings:
                print(f"Found {len(listings)} businesses using full state name pattern")
                businesses.extend(listings)
        except Exception as e:
            print(f"Error finding by full state name pattern: {str(e)}")
            
        try:
            # Look for any text containing state's ZIP code prefixes
            zip_prefixes = self.state_zip_prefixes.get(state, [])
            zip_patterns = []
            for prefix in zip_prefixes:
                zip_patterns.append(f"contains(text(), '{prefix}')")
            if zip_patterns:
                zip_xpath = " or ".join(zip_patterns)
                listings = self.driver.find_elements(By.XPATH, f"//div[{zip_xpath}]/..")
                if listings:
                    print(f"Found {len(listings)} businesses using ZIP code pattern")
                    businesses.extend(listings)
        except Exception as e:
            print(f"Error finding by ZIP code pattern: {str(e)}")
            
        # Remove duplicates while preserving order
        seen = set()
        unique_businesses = []
        for business in businesses:
            try:
                text = business.text.strip()
                if text and text not in seen:
                    seen.add(text)
                    unique_businesses.append(business)
            except:
                continue
                
        if unique_businesses:
            print(f"Found total of {len(unique_businesses)} unique businesses for {state}")
            return unique_businesses
            
        print(f"No business listings found for {state}")
        return []

    def extract_city(self, address):
        """Extract city from address"""
        try:
            # Look for city before state
            if ',' in address:
                city = address.split(',')[0].strip().split()[-1]  # Get last word before comma
                print(f"Found city: {city}")
                return city
            return "N/A"
        except Exception as e:
            print(f"Could not extract city: {str(e)}")
            return "N/A"

    def extract_state(self, address):
        """Extract state from address"""
        try:
            # Look for state abbreviation first (e.g., CA, NY, etc.)
            for state_abbr in self.state_mapping.keys():
                if f", {state_abbr}" in address.upper():
                    print(f"Found state by abbreviation: {state_abbr}")
                    return state_abbr
                    
            # Look for full state name if abbreviation not found
            for state_abbr, state_name in self.state_mapping.items():
                if state_name.upper() in address.upper():
                    print(f"Found state by full name: {state_abbr}")
                    return state_abbr
                    
            print("No state found in address")
            return "N/A"
        except Exception as e:
            print(f"Could not extract state: {str(e)}")
            return "N/A"

    def extract_zip_code(self, address, state):
        """Extract ZIP code from address and validate it for the state"""
        try:
            # Look for ZIP code after state abbreviation or name
            state_pattern = f'(?:{state}|{self.state_zip_prefixes.get(state, "")})'
            zip_pattern = fr'{state_pattern}\s*(\d{{5}}(?:-\d{{4}})?)'
            match = re.search(zip_pattern, address, re.IGNORECASE)
            
            if match:
                zip_code = match.group(1).split('-')[0]  # Get first 5 digits
                if self.validate_zip_code(zip_code, state):
                    print(f"Found valid ZIP code for {state}: {zip_code}")
                    return zip_code
                    
            # Fallback: Look for any 5-digit number after a comma
            comma_zip_pattern = r',\s*(\d{5})\b'
            match = re.search(comma_zip_pattern, address)
            if match:
                zip_code = match.group(1)
                if self.validate_zip_code(zip_code, state):
                    print(f"Found valid ZIP code after comma for {state}: {zip_code}")
                    return zip_code
                    
            print(f"No valid ZIP code found for {state} in address")
            return "N/A"
        except Exception as e:
            print(f"Could not extract ZIP code: {str(e)}")
            return "N/A"

    def check_keywords_in_details(self, details_text):
        """Check if any of the keywords are present in the business details"""
        if not details_text:
            return False
        
        details_lower = details_text.lower()
        return any(keyword.lower() in details_lower for keyword in self.keywords_filter)

    def scrape_business_details(self, business_element, current_location):
        """Scrape details from a business listing"""
        try:
            # Get initial text content for business name and address
            content = business_element.text.strip()
            if not content:
                print("Empty business listing")
                return
                
            # Split into lines
            lines = content.split('\n')
            if len(lines) < 2:
                print("Insufficient business information")
                return
                
            # First line is typically the business name
            business_name = lines[0].strip()
            if not business_name:
                print("Could not find business name")
                return
                
            print(f"\nProcessing: {business_name}")
            
            # Skip if already processed
            if business_name in self.completed_businesses:
                print(f"Already processed: {business_name}")
                return
                
            # Second line is typically the address
            address = lines[1].strip() if len(lines) > 1 else "N/A"
            
            # Get state from current location
            state = self.get_state_from_location(current_location)
            if not state:
                print(f"Could not determine state from location: {current_location}")
                return
                
            # Extract address components
            city = self.extract_city(address)
            zip_code = self.extract_zip_code(address, state)
            
            # Click on the business name to view full details
            try:
                print("Clicking business listing...")
                name_link = self.driver.find_element(By.XPATH, f"//a[contains(text(), '{business_name}')]")
                name_link.click()
            except:
                try:
                    print("Link click failed, trying direct click...")
                    business_element.click()
                except:
                    try:
                        print("Direct click failed, trying JavaScript click...")
                        self.driver.execute_script("arguments[0].click();", business_element)
                    except Exception as e:
                        print(f"All click attempts failed: {str(e)}")
                        return
            
            # Wait for details page to load with loading checks
            details_load_attempts = 0
            max_details_attempts = 5
            while details_load_attempts < max_details_attempts:
                try:
                    # Check for loading indicators
                    loading_elements = self.driver.find_elements(By.XPATH, "//*[contains(text(), 'Loading...')]")
                    if loading_elements and any(el.is_displayed() for el in loading_elements):
                        print("Details page still loading, waiting...")
                        time.sleep(2)
                        details_load_attempts += 1
                        continue
                    
                    # Check if we have any content loaded
                    content_elements = self.driver.find_elements(By.XPATH, "//div[contains(@class, 'business-details') or contains(@class, 'profile')]")
                    if content_elements:
                        break
                    
                    # If no content found, wait and try again
                    time.sleep(2)
                    details_load_attempts += 1
                except Exception as e:
                    print(f"Error checking page load: {str(e)}")
                    time.sleep(2)
                    details_load_attempts += 1
            
            if details_load_attempts >= max_details_attempts:
                print("Details page failed to load properly")
                self.driver.back()
                time.sleep(2)
                return
            
            # Get phone number
            phone = "N/A"
            try:
                phone_elements = self.driver.find_elements(By.XPATH, "//*[contains(text(), '-') and contains(text(), '(')]")
                for element in phone_elements:
                    text = element.text.strip()
                    if '(' in text and ')' in text and '-' in text:
                        phone = text.replace('(', '').replace(')', '').replace('-', '').replace(' ', '')
                        print(f"Found phone number: {phone}")
                        break
            except:
                print("Could not find phone number")

            # Get additional details for keyword filtering
            additional_details = ""
            try:
                # Try to find business description or additional details
                detail_selectors = [
                    "//div[contains(@class, 'description')]",
                    "//div[contains(@class, 'about')]",
                    "//div[contains(@class, 'details')]",
                    "//p[contains(@class, 'description')]",
                    "//section[contains(@class, 'description')]",
                    "//div[contains(@class, 'business-info')]"
                ]
                
                for selector in detail_selectors:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    for element in elements:
                        if element.is_displayed():
                            text = element.text.strip()
                            if text:
                                additional_details += " " + text
                
                print("Found additional details:", additional_details[:100] + "..." if len(additional_details) > 100 else additional_details)
            except Exception as e:
                print(f"Error getting additional details: {str(e)}")

            # Check if keywords are present in additional details
            if not self.check_keywords_in_details(additional_details):
                print("No relevant keywords found in business details - skipping")
                self.driver.back()
                time.sleep(2)
                return
            
            # Store the data with separated city, state, and ZIP
            self.data.append({
                "Business Name": business_name,
                "Address": address,
                "City": city,
                "State": state,
                "ZIP Code": zip_code,
                "Phone": phone
            })
            
            # Mark as completed
            self.completed_businesses.add(business_name)
            print(f"Successfully processed: {business_name}")
            
            # Go back to results page
            print("Returning to results page...")
            self.driver.back()
            time.sleep(2)
            
        except Exception as e:
            print(f"Error processing business: {str(e)}")
            try:
                self.driver.back()
                time.sleep(2)
            except:
                pass
            
    def run_scraper(self, services, locations):
        """Main method to run the scraper"""
        self.load_progress()
        
        for location in locations:
            print(f"\n=== Starting scraping for location: {location} ===")
            location_data_count = 0  # Counter for businesses found in this location
            service_data_count = 0  # Counter for businesses found in current service
            
            for service in services:
                try:
                    print(f"\nSearching for {service} in {location}")
                    if not self.search_businesses(service, location):
                        print(f"Failed to search for {service} in {location}")
                        continue
                        
                    # Wait for results to load
                    time.sleep(3)
                    
                    page_number = 1
                    while True:
                        print(f"\nProcessing page {page_number}")
                        self.scroll_results()
                        
                        # Find business listings
                        businesses = self.find_business_listings(location)
                        
                        if not businesses:
                            print("No business listings found on this page")
                            break
                            
                        print(f"Found {len(businesses)} businesses on current page")
                        
                        for business in businesses:
                            self.scrape_business_details(business, location)
                            location_data_count += 1
                            service_data_count += 1
                            
                            # Save progress every 10 businesses
                            if service_data_count % 10 == 0:
                                print(f"\nSaving progress after {service_data_count} businesses for current service")
                                self.save_progress()
                            
                        # Try to find next page button with different selectors
                        next_button = None
                        for selector in [".next-page", ".next", "a[rel='next']", "a.next", "button.next", "[aria-label='Next']"]:
                            try:
                                next_button = self.driver.find_element(By.CSS_SELECTOR, selector)
                                if next_button and next_button.is_displayed() and next_button.is_enabled():
                                    break
                            except:
                                continue
                                
                        if not next_button or not next_button.is_enabled():
                            print("No more pages")
                            break
                            
                        try:
                            print("Clicking next page...")
                            next_button.click()
                            page_number += 1
                            time.sleep(3)
                            
                            # Verify page changed
                            if "page=" in self.driver.current_url or f"p={page_number}" in self.driver.current_url:
                                print(f"Successfully navigated to page {page_number}")
                            else:
                                print("Page navigation may have failed")
                                break
                        except Exception as e:
                            print(f"Failed to click next page button: {str(e)}")
                            break
                            
                except Exception as e:
                    print(f"Error processing {service} in {location}: {str(e)}")
                    continue
                    
                # Save progress after completing each service if any new data was collected
                if service_data_count > 0:
                    print(f"\nSaving data for service '{service}' ({service_data_count} businesses found)")
                    self.save_progress()
                service_data_count = 0  # Reset for next service
                    
            # Save progress after completing each location
            if location_data_count > 0:
                print(f"\nSaving final data for {location} ({location_data_count} businesses found)")
                self.save_progress()
                
            print(f"\n=== Completed all services for location: {location} ===\n")
            
        self.driver.quit()

class ScraperGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Ameera Tel Scraper")
        # Icon setting is handled by the debug_wrapper.py to ensure compatibility with PyInstaller bundled app
        self.is_running = False
        
        # Set specific window size for initial launch - matches the 2nd image proportions
        self.root.geometry("950x650")  # Width x Height
        
        # Set minimum window size
        self.root.minsize(800, 600)
        
        # Make all rows and columns resizable
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(0, weight=1)
        
        # Initialize dark mode variable
        self.dark_mode = BooleanVar(value=False)
        
        # Initialize headless mode variable
        self.headless_mode_var = BooleanVar(value=True)
        
        # Define color schemes
        self.color_schemes = {
            "light": {
                "bg": "#f0f0f0",
                "fg": "#000000",
                "text_bg": "#ffffff",
                "text_fg": "#000000",
                "button_bg": "#e0e0e0",
                "button_fg": "#000000",
                "highlight_bg": "#d0d0d0",
                "highlight_fg": "#000000"
            },
            "dark": {
                "bg": "#2d2d2d",
                "fg": "#ffffff",
                "text_bg": "#3d3d3d",
                "text_fg": "#ffffff",
                "button_bg": "#505050",
                "button_fg": "#ffffff",
                "highlight_bg": "#606060",
                "highlight_fg": "#ffffff"
            }
        }
        
        # Initialize default API keys
        self.default_deepseek_api = "sk-daa6135905344163b458fd2b44f60a02"
        self.default_llama_api = "LA-53fd13000ccf4eacbcc2b7dbd38d3b53c7426698e2cd4cf6b31c574ccc4f7312"
        
        # Add state mapping dictionary
        self.state_mapping = {
            'AK': 'Alaska', 'AL': 'Alabama', 'AR': 'Arkansas', 'AZ': 'Arizona',
            'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut', 'DC': 'District of Columbia',
            'DE': 'Delaware', 'FL': 'Florida', 'GA': 'Georgia', 'HI': 'Hawaii',
            'IA': 'Iowa', 'ID': 'Idaho', 'IL': 'Illinois', 'IN': 'Indiana',
            'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'MA': 'Massachusetts',
            'MD': 'Maryland', 'ME': 'Maine', 'MI': 'Michigan', 'MN': 'Minnesota',
            'MO': 'Missouri', 'MS': 'Mississippi', 'MT': 'Montana', 'NC': 'North Carolina',
            'ND': 'North Dakota', 'NE': 'Nebraska', 'NH': 'New Hampshire', 'NJ': 'New Jersey',
            'NM': 'New Mexico', 'NV': 'Nevada', 'NY': 'New York', 'OH': 'Ohio',
            'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 'RI': 'Rhode Island',
            'SC': 'South Carolina', 'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas',
            'UT': 'Utah', 'VA': 'Virginia', 'VT': 'Vermont', 'WA': 'Washington',
            'WI': 'Wisconsin', 'WV': 'West Virginia', 'WY': 'Wyoming'
        }
        
        # Define state to timezone mapping
        self.state_to_timezone = {
            # Eastern Time Zone
            'CT': 'Eastern', 'DE': 'Eastern', 'FL': 'Eastern', 'GA': 'Eastern',
            'IN': 'Eastern', 'KY': 'Eastern', 'MA': 'Eastern', 'MD': 'Eastern',
            'ME': 'Eastern', 'MI': 'Eastern', 'NC': 'Eastern', 'NH': 'Eastern',
            'NJ': 'Eastern', 'NY': 'Eastern', 'OH': 'Eastern', 'PA': 'Eastern',
            'RI': 'Eastern', 'SC': 'Eastern', 'TN': 'Eastern', 'VA': 'Eastern',
            'VT': 'Eastern', 'WV': 'Eastern', 'DC': 'Eastern',
            
            # Central Time Zone
            'AL': 'Central', 'AR': 'Central', 'IA': 'Central', 'IL': 'Central',
            'KS': 'Central', 'LA': 'Central', 'MN': 'Central', 'MO': 'Central',
            'MS': 'Central', 'ND': 'Central', 'NE': 'Central', 'OK': 'Central',
            'SD': 'Central', 'TX': 'Central', 'WI': 'Central',
            
            # Mountain Time Zone
            'CO': 'Mountain', 'ID': 'Mountain', 'MT': 'Mountain', 'NM': 'Mountain',
            'UT': 'Mountain', 'WY': 'Mountain', 'AZ': 'Mountain',
            
            # Pacific Time Zone
            'CA': 'Pacific', 'NV': 'Pacific', 'OR': 'Pacific', 'WA': 'Pacific',
            
            # Alaska Time Zone
            'AK': 'Alaska',
            
            # Hawaii-Aleutian Time Zone
            'HI': 'Hawaii'
        }
        
        # Create variables for AI features
        self.use_ai_var = BooleanVar(value=False)
        self.use_deepseek_var = BooleanVar(value=True)
        self.use_llama_var = BooleanVar(value=False)
        self.detect_missing_info_var = BooleanVar(value=False)
        self.deepseek_api_key = StringVar(value=self.default_deepseek_api)
        self.llama_api_key = StringVar(value=self.default_llama_api)
        
        # Add new AI options
        self.use_huggingface_var = BooleanVar(value=False)
        self.use_sentence_transformer_var = BooleanVar(value=False)
        self.use_web_verify_var = BooleanVar(value=False)
        self.use_geocoding_var = BooleanVar(value=False)
        
        # Initialize sentence transformer model as None
        self.sentence_model = None
        
        # Create main frame
        self.main_frame = ttk.Frame(root, padding="10")
        self.main_frame.grid(row=0, column=0, sticky=(N, W, E, S))
        
        # Configure row and column weights for responsiveness
        for i in range(7):  # We'll have about 7 rows
            # Give more weight to input areas (row 1) and console (row 5)
            weight = 3 if i == 1 else (2 if i == 5 else 0)
            self.main_frame.grid_rowconfigure(i, weight=weight)
        
        for i in range(3):  # We'll have 3 columns
            self.main_frame.grid_columnconfigure(i, weight=1)
            
        # Create all the UI elements
        self.create_input_areas()
        self.create_options_area()
        self.create_button_areas()
        self.create_console_area()
        
        # Add default values for input fields
        self.default_values = {
            'keywords': "machine shop, manufacturing, metal fabrication",
            'symbols': "@, #, $, %, ^, &, *",
            'symbol_columns': "Company Name, Address",
            'duplicate_columns': "Company Name, Phone, Address",
            'column_order': "Phone, Company Name, Address, City, State, ZIP Code",
            'check_column': "Phone",
            'condition': "is blank",
            'blank_rows_columns': "Company Name, Phone, Address"
        }
        
        # Load default values
        self.load_defaults()
        
        # Create data directory if it doesn't exist
        if not os.path.exists("data"):
            os.makedirs("data")
            self.console.insert(END, "Created data directory\n")
            self.console.see(END)
            
        # Disable sentence transformer option if not available
        if not SENTENCE_TRANSFORMERS_AVAILABLE:
            self.use_sentence_transformer_var.set(False)
            self.console.insert(END, "Sentence Transformers is not available. Some AI features will be disabled.\n")
            self.console.see(END)
        
        # Add verification control variables
        self.verification_running = False
        self.stop_verification_flag = False
        
        # Add city library for all states
        self.city_library = self._create_city_library()
    
    def create_input_areas(self):
        """Create the three input text areas at the top of the GUI"""
        # Keywords area (left column)
        ttk.Label(self.main_frame, text="Keywords Filter (one per line):").grid(
            column=0, row=0, sticky=(W), padx=5, pady=(5, 0))
        
        self.keywords_text = scrolledtext.ScrolledText(self.main_frame, height=15)
        self.keywords_text.grid(column=0, row=1, sticky=(N, W, E, S), padx=5, pady=5)
        
        # Services area (middle column)
        ttk.Label(self.main_frame, text="Services (one per line):").grid(
            column=1, row=0, sticky=(W), padx=5, pady=(5, 0))
        
        self.services_text = scrolledtext.ScrolledText(self.main_frame, height=15)
        self.services_text.grid(column=1, row=1, sticky=(N, W, E, S), padx=5, pady=5)
        
        # Locations area (right column)
        ttk.Label(self.main_frame, text="Locations (one per line):").grid(
            column=2, row=0, sticky=(W), padx=5, pady=(5, 0))
        
        self.locations_text = scrolledtext.ScrolledText(self.main_frame, height=15)
        self.locations_text.grid(column=2, row=1, sticky=(N, W, E, S), padx=5, pady=5)
    
    def create_options_area(self):
        """Create the dark mode checkbox and data tools button area"""
        # Create a frame for the options in the bottom-right
        options_frame = ttk.Frame(self.main_frame)
        options_frame.grid(column=2, row=2, sticky=(E), padx=5, pady=2)
        
        # Headless Mode checkbox - aligned to the right
        self.headless_mode_chk = ttk.Checkbutton(options_frame, text="Headless Mode", 
                                           variable=self.headless_mode_var)
        self.headless_mode_chk.pack(side=LEFT, padx=(0, 5))
        
        # Dark Mode checkbox - aligned to the right
        self.dark_mode_chk = ttk.Checkbutton(options_frame, text="Dark Mode", 
                                           variable=self.dark_mode, 
                                           command=self.toggle_dark_mode)
        self.dark_mode_chk.pack(side=LEFT, padx=(0, 5))
        
        # Data Tools button - aligned to the right
        self.data_tools_btn = ttk.Button(options_frame, text="Data Tools", 
                                      command=self.open_data_tools)
        self.data_tools_btn.pack(side=LEFT, padx=0)
    
    def create_button_areas(self):
        """Create the button areas (main buttons and import buttons)"""
        # Main control buttons
        buttons_frame = ttk.Frame(self.main_frame)
        buttons_frame.grid(column=0, row=3, columnspan=3, sticky=(W, E), padx=5, pady=5)
        
        # Make columns even
        for i in range(4):
            buttons_frame.grid_columnconfigure(i, weight=1)
        
        # Add main buttons
        self.run_btn = ttk.Button(buttons_frame, text="Run Scraper", command=self.start_scraper)
        self.run_btn.grid(column=0, row=0, padx=5, pady=5, sticky=(W, E))
        
        self.stop_btn = ttk.Button(buttons_frame, text="Stop Scraper", 
                                 command=self.stop_scraper, state=DISABLED)
        self.stop_btn.grid(column=1, row=0, padx=5, pady=5, sticky=(W, E))
        
        self.load_defaults_btn = ttk.Button(buttons_frame, text="Load Defaults", 
                                         command=self.load_defaults)
        self.load_defaults_btn.grid(column=2, row=0, padx=5, pady=5, sticky=(W, E))
        
        self.open_folder_btn = ttk.Button(buttons_frame, text="Open Data Folder", 
                                       command=self.open_data_folder)
        self.open_folder_btn.grid(column=3, row=0, padx=5, pady=5, sticky=(W, E))
        
        # Import buttons
        import_frame = ttk.Frame(self.main_frame)
        import_frame.grid(column=0, row=4, columnspan=3, sticky=(W, E), padx=5, pady=5)
        
        # Make columns even
        for i in range(3):
            import_frame.grid_columnconfigure(i, weight=1)
        
        # Add import buttons
        ttk.Button(import_frame, text="Import Keywords", 
                  command=lambda: self.import_from_file(self.keywords_text)).grid(
            column=0, row=0, padx=5, pady=5, sticky=(W, E))
        
        ttk.Button(import_frame, text="Import Services", 
                  command=lambda: self.import_from_file(self.services_text)).grid(
            column=1, row=0, padx=5, pady=5, sticky=(W, E))
        
        ttk.Button(import_frame, text="Import Locations", 
                  command=lambda: self.import_from_file(self.locations_text)).grid(
            column=2, row=0, padx=5, pady=5, sticky=(W, E))
    
    def create_console_area(self):
        """Create the console output area at the bottom"""
        # Console output
        self.console = scrolledtext.ScrolledText(self.main_frame, height=10)
        self.console.grid(column=0, row=5, columnspan=3, sticky=(N, W, E, S), padx=5, pady=5)

    def _create_city_library(self):
        """Create a comprehensive city library for all US states"""
        # This is a sample - you should expand this with more cities
        return {
            'WA': {'seattle', 'spokane', 'tacoma', 'vancouver', 'bellevue', 'kent', 'yakima', 
                  'renton', 'federal way', 'bellingham', 'everett', 'kirkland', 'redmond', 
                  'lynnwood', 'shoreline', 'olympia', 'pullman', 'richland', 'kennewick', 
                  'auburn', 'puyallup', 'bremerton', 'marysville', 'lakewood', 'bothell', 
                  'longview', 'edmonds', 'mount vernon', 'walla walla', 'burien', 'lacey', 
                  'issaquah', 'poulsbo', 'woodinville', 'monroe', 'camas', 'ridgefield', 
                  'buckley', 'kingston', 'wenatchee', 'aberdeen', 'yakima', 'kirkland', 
                  'redmond', 'lynnwood', 'monroe', 'camas', 'ridgefield', 'buckley', 
                  'kingston', 'wenatchee', 'aberdeen'},
            # Add other states here...
        }

    def identify_data_type(self, value):
        """Improved method to identify data type with better pattern matching"""
        if pd.isna(value) or value == '':
            return None
            
        value = str(value).strip()
        
        # Phone number pattern (handles various formats)
        phone_pattern = r'^\(?\d{3}\)?[-\s]?\d{3}[-\s]?\d{4}$'
        if re.match(phone_pattern, value.replace('.', '-')):
            return 'Phone'
            
        # City, State pattern (e.g., "Portland, OR" or "Vancouver, WA")
        city_state_pattern = r'^[A-Za-z\s.-]+,\s*[A-Z]{2}$'
        if re.match(city_state_pattern, value):
            # Split into city and state
            city, state = value.split(',')
            return 'City'  # We'll handle the state separately
            
        # State pattern (2 letter code)
        state_pattern = r'^[A-Z]{2}$'
        if re.match(state_pattern, value.strip()):
            return 'State'
            
        # ZIP code pattern
        zip_pattern = r'^\d{5}(-\d{4})?$'
        if re.match(zip_pattern, value):
            return 'ZIP Code'
            
        # Address patterns
        address_indicators = [
            r'^\d+\s+[A-Za-z0-9\s.-]+(?:Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Lane|Ln|Way|Circle|Cir|Boulevard|Blvd|Highway|Hwy|Suite|Ste|Box|Unit|#)',
            r'^PO Box \d+',
            r'^\d{3,5}\s+[A-Za-z0-9\s.-]+$'  # Basic street number + name pattern
        ]
        
        for pattern in address_indicators:
            if re.match(pattern, value, re.IGNORECASE):
                return 'Address'
        
        # Company name patterns - check this last
        company_indicators = [
            'Inc', 'LLC', 'Corp', 'Corporation', 'Co', 'Company', 'Ltd', 'Limited',
            'Services', 'Solutions', 'Industries', 'Products', 'Manufacturing',
            'Construction', 'Design', 'Engineering', 'Fabrication', 'Steel', 'Metal'
        ]
        
        # Check if it's likely a company name (contains company indicators and no address patterns)
        if any(indicator.lower() in value.lower() for indicator in company_indicators) and \
           not any(re.match(pattern, value, re.IGNORECASE) for pattern in address_indicators):
            return 'Company Name'
            
        return None

    def get_zip_code_from_address(self, address, city, state):
        """Get ZIP code from address using direct mapping"""
        try:
            # First try to extract ZIP from address if it's there
            zip_pattern = r'\b\d{5}(?:-\d{4})?\b'
            match = re.search(zip_pattern, address)
            if match:
                return match.group(0)
            
            # Use USPS-style state abbreviations
            state_abbrev = {
                'Oregon': 'OR', 'Washington': 'WA',
                'OR': 'OR', 'WA': 'WA'  # Already abbreviated forms
            }.get(state, state)
            
            # ZIP code mapping for known cities
            zip_mapping = {
                ('Portland', 'OR'): '97201',
                ('Beaverton', 'OR'): '97005',
                ('Hillsboro', 'OR'): '97123',
                ('Vancouver', 'WA'): '98660',
                ('Tigard', 'OR'): '97223',
                ('Lake Oswego', 'OR'): '97034',
                ('Tualatin', 'OR'): '97062',
                ('Forest Grove', 'OR'): '97116',
                ('Newberg', 'OR'): '97132',
                ('Gaston', 'OR'): '97119',
                ('Cornelius', 'OR'): '97113',
                ('Molalla', 'OR'): '97038',
                ('North Plains', 'OR'): '97133'
            }
            
            # Try to get ZIP from our mapping
            city_state_key = (city.strip(), state_abbrev.strip())
            return zip_mapping.get(city_state_key, '')
            
        except Exception as e:
            print(f"Error getting ZIP code: {str(e)}")
            return ''

    def auto_arrange_all_columns(self, df):
        """Improved method to arrange columns with custom column order"""
        try:
            # Use custom column order if available
            standard_order = self.column_order if hasattr(self, 'column_order') else [
                'Company Name', 'Address', 'City', 'State', 'ZIP Code', 'Phone'
            ]
            
            # Create a copy of the dataframe to avoid modifying the origi
            processed_df = df.copy()
            
            # Initialize all standard columns if they don't exist
            for col in standard_order:
                if col not in processed_df.columns:
                    processed_df[col] = None
            
            # Process each row individually
            for idx, row in processed_df.iterrows():
                # Create a dictionary to store the processed data for this row
                processed_data = {col: None for col in standard_order}
                
                # First pass: identify clear matches
                for col, value in row.items():
                    if pd.isna(value) or value == '':
                        continue
                    
                    # Clean the value
                    value = str(value).strip()
                    
                    # Identify data type
                    data_type = self.identify_data_type(value)
                    
                    if data_type:
                        if data_type in standard_order and not processed_data[data_type]:
                            processed_data[data_type] = value
                            
                            # If we found a city with state, split them
                            if data_type == 'City' and ',' in value:
                                city, state = value.split(',')
                                processed_data['City'] = city.strip()
                                processed_data['State'] = state.strip()
                
                # Second pass: handle unmatched data
                for col, value in row.items():
                    if pd.isna(value) or value == '':
                        continue
                        
                    value = str(value).strip()
                    
                    # If we haven't found a company name yet, and this value doesn't match other patterns,
                    # it's likely a company name
                    if not processed_data['Company Name'] and \
                       not any(processed_data[col] == value for col in standard_order):
                        processed_data['Company Name'] = value
                
                # Get ZIP code if missing
                if not processed_data['ZIP Code'] and processed_data['Address'] and \
                   processed_data['City'] and processed_data['State']:
                    processed_data['ZIP Code'] = self.get_zip_code_from_address(
                        processed_data['Address'],
                        processed_data['City'],
                        processed_data['State']
                    )
                
                # Update the row with processed data
                for col in standard_order:
                    if processed_data[col] is not None:
                        # Handle numeric columns differently
                        if col == 'ZIP Code' or col == 'Phone':
                            # If the value is empty, use NaN instead of empty string
                            if processed_data[col] == '':
                                processed_df.at[idx, col] = np.nan
                            # Try to convert to numeric if it's a numeric column
                            elif pd.api.types.is_numeric_dtype(processed_df[col]):
                                try:
                                    # Try to convert to a number if needed
                                    processed_df.at[idx, col] = pd.to_numeric(processed_data[col], errors='coerce')
                                except:
                                    # If conversion fails, store as a string by converting the column first
                                    if processed_df[col].dtype != 'object':
                                        processed_df[col] = processed_df[col].astype('object')
                                    processed_df.at[idx, col] = processed_data[col]
                            else:
                                processed_df.at[idx, col] = processed_data[col]
                        else:
                            # For non-numeric columns, assign directly
                            processed_df.at[idx, col] = processed_data[col]
            
            # Reorder columns
            processed_df = processed_df[standard_order]
            
            # Clean up the data - handle each column based on its data type
            for col in processed_df.columns:
                # Convert numeric columns like ZIP Code to strings before filling NaN values
                if col in ['ZIP Code', 'Phone'] and pd.api.types.is_numeric_dtype(processed_df[col]):
                    # Convert to string type first to safely handle empty values
                    processed_df[col] = processed_df[col].astype('object')
            
            # Now it's safe to fill NaN values with empty strings
            processed_df = processed_df.fillna('')
            processed_df = processed_df.replace('N/A', '')
            
            return processed_df
            
        except Exception as e:
            print(f"Error in auto_arrange_all_columns: {str(e)}")
            return df

    def load_defaults(self):
        default_services = [
            "Machine Shops", "CNC Manufacturing", "Tool Die", "Tool & Die", 
            "Metal Fabrication", "Precision Engineering", "Metal Stamping", 
            "Metal Casting", "Metal Forging", "Metal Welding", "Metal Cutting", 
            "Metal Finishing", "Metal Coating", "Metal Polishing", "Metal Grinding", 
            "Metal Drilling", "Metal Milling", "Metal Turning", "Metal Bending", 
            "Metal Rolling", "Metal Extrusion", "Metal Pressing", "Metal Shearing", 
            "Metal Punching", "Metal Engraving", "Metal Etching", "Metal Anodizing", 
            "Metal Heat Treating", "Metal Hardening", "Metal Tempering", "Metal Alloys", 
            "Stainless Steel", "Aluminum", "Brass", "Copper", "Bronze", "Titanium", 
            "Iron", "Steel", "Sheet Metal", "Metal Tubing", "Metal Pipes", "Metal Bars", 
            "Metal Rods", "Metal Plates", "Metal Sheets", "Metal Components", 
            "Metal Parts", "Metal Assemblies", "Metal Structures", "Metal Products", 
            "Metal Tools", "Metal Equipment", "Metal Machinery", "Metal Supplies", 
            "Metal Services", "Metal Repair", "Metal Maintenance", "Metal Restoration", 
            "Metal Recycling", "Metal Testing", "Metal Inspection", "Metal Quality Control", 
            "Metal Prototyping", "Metal Design", "Metal Engineering", "Metal Consulting", 
            "Metal Solutions", "Metal Innovations", "Metal Technology", "Metal Automation", 
            "Metal Robotics", "Metal 3D Printing", "Metal Additive Manufacturing", 
            "Metal Laser Cutting", "Metal Waterjet Cutting", "Metal Plasma Cutting", 
            "Metal CNC Machining", "Metal EDM Machining", "Metal Wire EDM", 
            "Metal Powder Coating", "Metal Galvanizing", "Metal Electroplating", 
            "Metal Surface Treatment", "Metal Corrosion Protection", "Metal Rust Prevention", 
            "Metal Fabricators", "Metal Manufacturers", "Metal Suppliers", "Metal Distributors", 
            "Metal Wholesalers", "Metal Retailers", "Metal Exporters", "Metal Importers", 
            "Metal Traders", "Metal Brokers", "Metal Consultants", "Metal Contractors", 
            "Metal Installers", "Metal Technicians", "Metal Specialists", "Metal Experts", 
            "Metal Professionals", "Metal Artisans", "Metal Craftsmen", "Metal Workers", 
            "Metal Laborers", "Metal Operators", "Metal Engineers", "Metal Designers", 
            "Metal Architects", "Metal Artists", "Metal Sculptors", "Metal Jewelers", 
            "Metal Blacksmiths", "Metal Welders", "Metal Cutters", "Metal Grinders", 
            "Metal Polishers", "Metal Finishers", "Metal Coaters", "Metal Anodizers", 
            "Metal Heat Treaters", "Metal Testers", "Metal Inspectors", "Metal Quality Controllers", 
            "Metal Prototypers", "Metal Researchers", "Metal Developers", "Metal Innovators", 
            "Metal Technologists", "Metal Automation Specialists", "Metal Robotics Engineers", 
            "Metal 3D Printing Experts", "Metal Additive Manufacturing Specialists", 
            "Metal Laser Cutting Operators", "Metal Waterjet Cutting Operators", 
            "Metal Plasma Cutting Operators", "Metal CNC Machining Operators", 
            "Metal EDM Machining Operators", "Metal Wire EDM Operators", 
            "Metal Powder Coating Technicians", "Metal Galvanizing Technicians", 
            "Metal Electroplating Technicians", "Metal Surface Treatment Specialists", 
            "Metal Corrosion Protection Experts", "Metal Rust Prevention Specialists"
        ]
        
        default_locations = [
            "Seattle, WA", "Portland, OR", "Los Angeles, CA", "Las Vegas, NV",
            "Boise, ID", "Salt Lake City, UT", "Phoenix, AZ", "Billings, MT",
            "Cheyenne, WY", "Denver, CO", "Albuquerque, NM", "Fargo, ND",
            "Sioux Falls, SD", "Omaha, NE", "Wichita, KS", "Oklahoma City, OK",
            "Houston, TX", "Minneapolis, MN", "Des Moines, IA", "St. Louis, MO",
            "Little Rock, AR", "New Orleans, LA", "Jackson, MS", "Birmingham, AL",
            "Nashville, TN", "Louisville, KY", "Charleston, WV", "Richmond, VA",
            "Columbus, OH", "Indianapolis, IN", "Chicago, IL", "Milwaukee, WI",
            "Detroit, MI", "Philadelphia, PA", "Newark, NJ", "Wilmington, DE",
            "Baltimore, MD", "Washington, D.C.", "New York City, NY",
            "Hartford, CT", "Providence, RI", "Boston, MA", "Manchester, NH",
            "Portland, ME", "Burlington, VT", "Charlotte, NC", "Columbia, SC",
            "Atlanta, GA", "Miami, FL"
        ]
        
        self.keywords_text.delete('1.0', END)
        self.keywords_text.insert(END, '\n'.join(default_services))
        
        self.services_text.delete('1.0', END)
        self.services_text.insert(END, '\n'.join(default_services))
        
        self.locations_text.delete('1.0', END)
        self.locations_text.insert(END, '\n'.join(default_locations))
        
    def get_input_list(self, text_widget, default):
        lines = text_widget.get('1.0', END).splitlines()
        return [line.strip() for line in lines if line.strip()] or default
        
    def start_scraper(self):
        """Start the scraping process in a separate thread"""
        if self.is_running:
            messagebox.showwarning("Warning", "Scraper is already running!")
            return
            
        self.is_running = True
        self.run_btn.config(state=DISABLED)
        self.stop_btn.config(state=NORMAL)
        self.console.delete('1.0', END)
        
        # Get user inputs or use defaults
        keywords = self.get_input_list(self.keywords_text, ["Machine Shops", "CNC Manufacturing", "Tool Die", "Tool & Die", "Metal Fabrication"])
        services = self.get_input_list(self.services_text, ["Machine Shops", "CNC Manufacturing", "Tool Die", "Tool & Die", "Metal Fabrication"])
        locations = self.get_input_list(self.locations_text, ["Seattle, WA", "Portland, OR", "Los Angeles, CA", "Las Vegas, NV", "Boise, ID"])
        
        if not services or not locations:
            messagebox.showerror("Error", "Both services and locations must be provided!")
            self.run_btn.config(state=NORMAL)
            self.stop_btn.config(state=DISABLED)
            self.is_running = False
            return
            
        # Create scraper with headless mode setting
        self.scraper = CitysearchScraper(keywords=keywords, headless=self.headless_mode_var.get())
        
        def run_thread():
            try:
                self.scraper.run_scraper(services, locations)
            except Exception as e:
                self.console.insert(END, f"Error: {str(e)}\n")
            finally:
                self.is_running = False
                self.run_btn.config(state=NORMAL)
                self.stop_btn.config(state=DISABLED)
                
        self.scraper_thread = threading.Thread(target=run_thread, daemon=True)
        self.scraper_thread.start()

    def stop_scraper(self):
        """Stop the running scraper and force merge data"""
        if not self.is_running:
            return
            
        if messagebox.askyesno("Confirm Stop", "Are you sure you want to stop the scraper? This will merge all data before closing."):
            # Set termination flag first
            self.is_running = False
            
            # Set stop flag in the scraper instance if it exists
            if hasattr(self, 'scraper') and self.scraper:
                self.scraper.stop_flag = True
                
            # Force merge data for all states
            self.console.insert(END, "Starting data merge process...\n")
            self.root.update()  # Update the GUI to show the message
            
            # Get all state directories
            data_dir = "data"
            if os.path.exists(data_dir):
                states = [d for d in os.listdir(data_dir) if os.path.isdir(os.path.join(data_dir, d))]
                for state in states:
                    try:
                        self.console.insert(END, f"Merging data for {state}...\n")
                        self.root.update()  # Update the GUI
                        if hasattr(self, 'scraper') and self.scraper:
                            self.scraper.merge_excel_files(state)
                    except Exception as e:
                        self.console.insert(END, f"Error merging data for {state}: {str(e)}\n")
            
            self.console.insert(END, "Data merge completed.\n")
            
            # Close the scraper and driver
            try:
                if hasattr(self, 'scraper') and self.scraper:
                    if hasattr(self.scraper, 'driver'):
                        self.scraper.driver.quit()
                    del self.scraper
            except Exception as e:
                self.console.insert(END, f"Error closing scraper: {str(e)}\n")
            
            # Terminate the thread
            if hasattr(self, 'scraper_thread'):
                try:
                    # This is more forceful termination
                    import ctypes
                    id = self.scraper_thread.ident
                    if id is not None:
                        res = ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_long(id), ctypes.py_object(SystemExit))
                        if res == 0:
                            raise ValueError("Invalid thread ID")
                        elif res != 1:
                            ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_long(id), None)
                            raise SystemError("PyThreadState_SetAsyncExc failed")
                except Exception as e:
                    self.console.insert(END, f"Error terminating thread: {str(e)}\n")
                finally:
                    del self.scraper_thread
            
            self.console.insert(END, "Scraper stopped by user.\n")
            self.run_btn.config(state=NORMAL)
            self.stop_btn.config(state=DISABLED)

    def import_from_file(self, text_widget):
        """Import text from a file into the specified text widget"""
        from tkinter import filedialog
        file_path = filedialog.askopenfilename(
            title="Select a text file",
            filetypes=(("Text files", "*.txt"), ("All files", "*.*"))
        )
        if file_path:
            try:
                with open(file_path, 'r') as file:
                    content = file.read()
                    text_widget.delete('1.0', END)
                    text_widget.insert(END, content)
                self.console.insert(END, f"Successfully imported from {file_path}\n")
            except Exception as e:
                self.console.insert(END, f"Error importing file: {str(e)}\n")

    def open_data_folder(self):
        """Open the data folder in the system file explorer"""
        import os
        import platform
        import subprocess
        
        data_folder = "data"
        if not os.path.exists(data_folder):
            os.makedirs(data_folder)
            
        try:
            if platform.system() == "Windows":
                os.startfile(data_folder)
            elif platform.system() == "Darwin":  # macOS
                subprocess.Popen(["open", data_folder])
            else:  # linux variants
                subprocess.Popen(["xdg-open", data_folder])
            self.console.insert(END, f"Opened data folder: {os.path.abspath(data_folder)}\n")
        except Exception as e:
            self.console.insert(END, f"Error opening folder: {str(e)}\n")

    def open_data_tools(self):
        """Open the Data Tools window"""
        self.data_tools_window = Toplevel(self.root)
        self.data_tools_window.title("Data Tools")
        # Try to use the same icon as the main window
        try:
            # Look for the icon in various locations
            icon_paths = []
            
            # Check next to the executable first for bundled app
            if getattr(sys, 'frozen', False):
                import sys
                exe_dir = os.path.dirname(sys.executable)
                icon_paths.append(os.path.join(exe_dir, "scraper_icon.ico"))
                icon_paths.append(os.path.join(exe_dir, "backup_icon.ico"))
            
            # Check the main directory
            icon_paths.append("scraper_icon.ico")
            icon_paths.append("backup_icon.ico")
            
            # Check PyInstaller bundle
            if hasattr(sys, '_MEIPASS'):
                icon_paths.append(os.path.join(sys._MEIPASS, "scraper_icon.ico"))
                icon_paths.append(os.path.join(sys._MEIPASS, "backup_icon.ico"))
            
            icon_set = False
            for path in icon_paths:
                if os.path.exists(path):
                    try:
                        self.data_tools_window.iconbitmap(default=path)
                        icon_set = True
                        break
                    except:
                        pass
        except:
            pass  # Ignore icon errors for the data tools window
        self.data_tools_window.minsize(800, 600)
        
        # Remove the '-topmost' attribute to allow other windows to be on top
        # self.data_tools_window.attributes('-topmost', True)  # Remove this line
        
        # Instead, make it transient to the main window
        self.data_tools_window.transient(self.root)
        
        # Create a canvas with scrollbar for the data tools window
        canvas = Canvas(self.data_tools_window)
        scrollbar = ttk.Scrollbar(self.data_tools_window, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        # Grid layout for canvas and scrollbar
        canvas.grid(row=1, column=0, sticky="nsew")
        scrollbar.grid(row=1, column=1, sticky="ns")
        
        # Configure grid weights
        self.data_tools_window.grid_rowconfigure(1, weight=1)
        self.data_tools_window.grid_columnconfigure(0, weight=1)
        
        # Add buttons at the top of the window
        buttons_frame = ttk.Frame(self.data_tools_window)
        buttons_frame.grid(row=0, column=0, columnspan=2, sticky="ew", padx=5, pady=5)
        
        # Create a grid layout for the buttons
        buttons_frame.columnconfigure(0, weight=1)
        buttons_frame.columnconfigure(1, weight=1)
        buttons_frame.columnconfigure(2, weight=1)
        
        # Add buttons in a single row
        ttk.Button(buttons_frame, text="Check All", 
                  command=self.check_all).grid(row=0, column=0, padx=5, pady=5, sticky="ew")
        ttk.Button(buttons_frame, text="Uncheck All",
                  command=self.uncheck_all).grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        ttk.Button(buttons_frame, text="Process Files",
                  command=self.check_and_process_files).grid(row=0, column=2, padx=5, pady=5, sticky="ew")
        
        # Create main sections frame with two columns
        main_sections_frame = ttk.Frame(scrollable_frame)
        main_sections_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        # Apply dark mode if active
        if self.dark_mode.get():
            colors = self.color_schemes["dark"]
            self.data_tools_window.configure(bg=colors["bg"])
            canvas.configure(bg=colors["bg"])
            
            # Apply colors to the main frames
            scrollable_frame.configure(style="Dark.TFrame")
            main_sections_frame.configure(style="Dark.TFrame")
            buttons_frame.configure(style="Dark.TFrame")
            
            # Apply the dark mode to all widgets in the Data Tools window
            self._apply_dark_mode_to_data_tools(self.data_tools_window, colors)
        
        # Left Column - AI Features and Processing Options
        left_column = ttk.Frame(main_sections_frame)
        left_column.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        
        # AI Features Section
        ai_section = ttk.LabelFrame(left_column, text="AI Features", padding="5")
        ai_section.grid(row=0, column=0, sticky="ew", padx=5, pady=5)
        
        ttk.Checkbutton(ai_section, text="Use AI for Column Arrangement", 
                       variable=self.use_ai_var).grid(row=0, column=0, sticky="w", padx=5, pady=2)
        
        # Remove the Web Verification Checkbox
        # ttk.Checkbutton(ai_section, text="Use Web Verification for Business Info", 
        #                variable=self.use_web_verify_var).grid(row=1, column=0, sticky="w", padx=5, pady=2)
        
        # AI Model Selection
        ai_model_frame = ttk.LabelFrame(ai_section, text="AI Model Selection", padding="5")
        ai_model_frame.grid(row=1, column=0, sticky="ew", padx=5, pady=5)  # Changed row from 2 to 1
        
        ttk.Radiobutton(ai_model_frame, text="Use Deepseek", variable=self.use_deepseek_var, 
                       value=True, command=lambda: self.use_llama_var.set(False)).grid(
                       row=0, column=0, sticky="w", padx=5, pady=2)
        ttk.Radiobutton(ai_model_frame, text="Use Llama", variable=self.use_llama_var,
                       value=True, command=lambda: self.use_deepseek_var.set(False)).grid(
                       row=1, column=0, sticky="w", padx=5, pady=2)
        
        # API Keys
        api_frame = ttk.LabelFrame(ai_section, text="API Keys", padding="5")
        api_frame.grid(row=2, column=0, sticky="ew", padx=5, pady=5)
        
        ttk.Label(api_frame, text="Deepseek API Key:").grid(row=0, column=0, sticky="w", padx=5, pady=2)
        ttk.Entry(api_frame, textvariable=self.deepseek_api_key, width=40).grid(
            row=0, column=1, sticky="ew", padx=5, pady=2)
        
        ttk.Label(api_frame, text="Llama API Key:").grid(row=1, column=0, sticky="w", padx=5, pady=2)
        ttk.Entry(api_frame, textvariable=self.llama_api_key, width=40).grid(
            row=1, column=1, sticky="ew", padx=5, pady=2)
        
        # Missing Information Detection
        ttk.Checkbutton(ai_section, text="Detect and Fill Missing Information using AI",
                       variable=self.detect_missing_info_var).grid(
                       row=3, column=0, sticky="w", padx=5, pady=2)
        
        # Data Processing Options Section
        processing_section = ttk.LabelFrame(left_column, text="Data Processing Options", padding="5")
        processing_section.grid(row=1, column=0, sticky="ew", padx=5, pady=5)
        
        # Create checkboxes for existing features
        self.merge_var = BooleanVar(value=True)
        self.remove_duplicates_var = BooleanVar(value=True)
        self.remove_data_var = BooleanVar(value=False)  # New variable for Remove Data
        self.remove_no_keyword_var = BooleanVar(value=False)  # Keep for backward compatibility
        self.remove_match_keyword_var = BooleanVar(value=False)  # Keep for backward compatibility
        self.remove_symbols_var = BooleanVar(value=False)
        self.auto_arrange_columns_var = BooleanVar(value=False)
        self.remove_blank_rows_var = BooleanVar(value=False)
        self.auto_arrange_all_columns_var = BooleanVar(value=False)
        self.separate_by_timezone_var = BooleanVar(value=False)  # New variable for timezone separation
        
        # Grid layout for existing feature checkboxes
        current_row = 0
        ttk.Checkbutton(processing_section, text="Merge Files", 
                       variable=self.merge_var).grid(row=current_row, column=0, sticky="w", padx=5, pady=2)
        current_row += 1
        
        ttk.Checkbutton(processing_section, text="Remove Duplicates (select 2 files for comparison)",
                       variable=self.remove_duplicates_var).grid(row=current_row, column=0, sticky="w", padx=5, pady=2)
        current_row += 1
        
        ttk.Checkbutton(processing_section, text="Remove Data",
                       variable=self.remove_data_var).grid(row=current_row, column=0, sticky="w", padx=5, pady=2)
        current_row += 1
        
        ttk.Checkbutton(processing_section, text="Remove Symbols",
                       variable=self.remove_symbols_var).grid(row=current_row, column=0, sticky="w", padx=5, pady=2)
        current_row += 1
        
        ttk.Checkbutton(processing_section, text="Custom Column Order", 
                       variable=self.auto_arrange_columns_var).grid(row=current_row, column=0, sticky="w", padx=5, pady=2)
        current_row += 1
        
        ttk.Checkbutton(processing_section, text="Remove Blank Rows",
                       variable=self.remove_blank_rows_var).grid(row=current_row, column=0, sticky="w", padx=5, pady=2)
        current_row += 1
        
        ttk.Checkbutton(processing_section, text="Auto Arrange All Columns",
                       variable=self.auto_arrange_all_columns_var).grid(row=current_row, column=0, sticky="w", padx=5, pady=2)
        current_row += 1
        
        ttk.Checkbutton(processing_section, text="Separate Data by State Timezone", 
                       variable=self.separate_by_timezone_var).grid(row=current_row, column=0, sticky="w", padx=5, pady=2)
        
        # Rest of code continues...
        
    def toggle_dark_mode(self):
        """Toggle between light and dark mode"""
        mode = "dark" if self.dark_mode.get() else "light"
        colors = self.color_schemes[mode]
        
        # Configure ttk styles for dark mode
        style = ttk.Style()
        if mode == "dark":
            style.theme_use("clam")  # Use a theme that supports customization
            style.configure("TFrame", background=colors["bg"])
            style.configure("Dark.TFrame", background=colors["bg"])
            style.configure("TLabel", background=colors["bg"], foreground=colors["fg"])
            style.configure("TButton", background=colors["button_bg"], foreground=colors["fg"])
            style.map("TButton", background=[('active', colors["highlight_bg"])], 
                     foreground=[('active', colors["highlight_fg"])])
            style.configure("TCheckbutton", background=colors["bg"], foreground=colors["fg"])
            style.configure("Dark.TCheckbutton", background=colors["bg"], foreground=colors["fg"])
            style.map("TCheckbutton", background=[('active', colors["highlight_bg"])])
            style.configure("TRadiobutton", background=colors["bg"], foreground=colors["fg"])
            style.map("TRadiobutton", background=[('active', colors["highlight_bg"])])
            
            # Fix LabelFrame header text
            style.configure("TLabelframe.Label", foreground=colors["fg"], background=colors["bg"])
            style.configure("TLabelframe", foreground=colors["fg"], background=colors["bg"])
        else:
            # Reset to default theme for light mode
            style.theme_use("default")
        
        # Apply colors to main window
        self.root.configure(bg=colors["bg"])
        
        # Apply to scrolledtext widgets
        for widget in [self.keywords_text, self.services_text, self.locations_text, self.console]:
            widget.configure(bg=colors["text_bg"], fg=colors["text_fg"])
            widget.configure(insertbackground=colors["fg"])  # Cursor color
        
        # Apply to buttons in the main window - search recursively for all Button widgets
        for widget in self.root.winfo_children():
            self._apply_button_colors(widget, colors)
        
        # Apply to data tools window if it exists
        if hasattr(self, 'data_tools_window') and self.data_tools_window.winfo_exists():
            self.data_tools_window.configure(bg=colors["bg"])
            
            # Apply to all widgets in the data tools window
            for widget in self.data_tools_window.winfo_children():
                self._apply_button_colors(widget, colors)
            
            # Apply the dark mode to all widgets in the Data Tools window
            self._apply_dark_mode_to_data_tools(self.data_tools_window, colors)
    
    def _apply_button_colors(self, widget, colors):
        """Helper method to apply colors to button widgets recursively"""
        try:
            if widget.winfo_class() == 'Button':
                widget.configure(
                    bg=colors["button_bg"], 
                    fg=colors["fg"],
                    activebackground=colors["highlight_bg"],
                    activeforeground=colors["highlight_fg"],
                    relief=RAISED,  # Make buttons stand out more
                    borderwidth=2
                )
            
            # Process children recursively
            for child in widget.winfo_children():
                self._apply_button_colors(child, colors)
        except (tk.TclError, AttributeError) as e:
            # Ignore errors for widgets that don't support these operations
            pass
    
    def _apply_dark_mode_to_data_tools(self, parent, colors):
        """Apply dark mode specifically to Data Tools window and its widgets"""
        # Process all children recursively
        for child in parent.winfo_children():
            try:
                widget_type = child.winfo_class()
                
                # Handle different types of widgets
                if widget_type in ['Frame', 'TFrame', 'Labelframe', 'TLabelframe']:
                    child.configure(bg=colors["bg"])
                elif widget_type in ['Label', 'TLabel']:
                    child.configure(bg=colors["bg"], fg=colors["fg"])
                elif widget_type == 'Button':
                    # For regular Button widgets (not ttk)
                    child.configure(bg=colors["button_bg"], 
                                  fg=colors["fg"],
                                  activebackground=colors["highlight_bg"],
                                  activeforeground=colors["highlight_fg"],
                                  relief=RAISED,  # Make buttons stand out more
                                  borderwidth=2)
                elif widget_type == 'TButton':
                    # For ttk Button widgets - already styled through ttk.Style
                    pass
                elif widget_type in ['Checkbutton', 'TCheckbutton', 'Radiobutton', 'TRadiobutton']:
                    # Special handling for checkbutton and radiobutton
                    if widget_type in ['Checkbutton', 'Radiobutton']:  # For non-ttk widgets
                        child.configure(bg=colors["bg"], fg=colors["fg"], 
                                      activebackground=colors["highlight_bg"],
                                      activeforeground=colors["highlight_fg"],
                                      selectcolor=colors["text_bg"])
                elif widget_type in ['Entry', 'TEntry']:
                    child.configure(bg=colors["text_bg"], fg=colors["text_fg"], 
                                   insertbackground=colors["fg"])
                elif widget_type in ['Text', 'ScrolledText']:
                    child.configure(bg=colors["text_bg"], fg=colors["text_fg"], 
                                   insertbackground=colors["fg"])
                elif widget_type == 'Canvas':
                    child.configure(bg=colors["bg"])
                    # Process any items in the canvas
                    for item_id in child.find_all():
                        if child.type(item_id) == "window":
                            # Get the widget in this canvas window
                            frame_widget = child.nametowidget(child.itemcget(item_id, "window"))
                            if frame_widget:
                                self._apply_dark_mode_to_data_tools(frame_widget, colors)
                elif widget_type == 'Listbox':
                    child.configure(bg=colors["text_bg"], fg=colors["text_fg"],
                                  selectbackground=colors["highlight_bg"],
                                  selectforeground=colors["highlight_fg"])
                
                # Continue with any grandchildren
                self._apply_dark_mode_to_data_tools(child, colors)
                
            except (tk.TclError, AttributeError) as e:
                # Ignore errors
                pass
    
    def apply_colors_to_children(self, parent, colors):
        """Recursively apply colors to all widgets"""
        for child in parent.winfo_children():
            try:
                widget_type = child.winfo_class()
                if widget_type in ['Frame', 'TFrame', 'Labelframe', 'TLabelframe']:
                    child.configure(bg=colors["bg"])
                elif widget_type in ['Label', 'TLabel']:
                    child.configure(bg=colors["bg"], fg=colors["fg"])
                elif widget_type == 'Button':
                    child.configure(bg=colors["button_bg"], fg=colors["fg"], 
                                  activebackground=colors["highlight_bg"], 
                                  activeforeground=colors["highlight_fg"])
                elif widget_type in ['Checkbutton', 'TCheckbutton', 'Radiobutton', 'TRadiobutton']:
                    if widget_type in ['Checkbutton', 'Radiobutton']:  # For non-ttk widgets
                        child.configure(bg=colors["bg"], fg=colors["fg"], 
                                      activebackground=colors["highlight_bg"], 
                                      activeforeground=colors["highlight_fg"],
                                      selectcolor=colors["text_bg"])
                elif widget_type in ['Entry', 'TEntry']:
                    child.configure(bg=colors["text_bg"], fg=colors["text_fg"], 
                                   insertbackground=colors["fg"])
                elif widget_type in ['Text', 'ScrolledText']:
                    child.configure(bg=colors["text_bg"], fg=colors["text_fg"], 
                                   insertbackground=colors["fg"])
                elif widget_type == 'Listbox':
                    child.configure(bg=colors["text_bg"], fg=colors["text_fg"], 
                                   selectbackground=colors["highlight_bg"], 
                                   selectforeground=colors["highlight_fg"])
            except (tk.TclError, AttributeError) as e:
                # Print error info to console for debugging
                print(f"Error styling widget {widget_type if 'widget_type' in locals() else 'unknown'}: {str(e)}")
                pass
            
            # Recursively apply to children of this widget
            self.apply_colors_to_children(child, colors)

    def check_all(self):
        """Check all checkboxes"""
        self.merge_var.set(True)
        self.remove_duplicates_var.set(True)
        self.remove_data_var.set(True)  # Set the new variable
        # No longer directly set the old variables
        # self.remove_no_keyword_var.set(True)
        # self.remove_match_keyword_var.set(True)
        self.remove_symbols_var.set(True)
        self.auto_arrange_columns_var.set(True)
        self.remove_blank_rows_var.set(True)
        self.auto_arrange_all_columns_var.set(True)
        self.separate_by_timezone_var.set(True)  # Set the new timezone variable

    def uncheck_all(self):
        """Uncheck all checkboxes"""
        self.merge_var.set(False)
        self.remove_duplicates_var.set(False)
        self.remove_data_var.set(False)  # Set the new variable
        # No longer directly set the old variables
        # self.remove_no_keyword_var.set(False)
        # self.remove_match_keyword_var.set(False)
        self.remove_symbols_var.set(False)
        self.auto_arrange_columns_var.set(False)
        self.remove_blank_rows_var.set(False)
        self.auto_arrange_all_columns_var.set(False)
        self.separate_by_timezone_var.set(False)  # Set the new timezone variable

    def toggle_keywords_entry(self, *args):
        """Toggle keywords entry and import button based on checkbox states"""
        if self.remove_no_keyword_var.get() or self.remove_match_keyword_var.get():
            self.keywords_entry.config(state='normal')
            self.keywords_import_btn.config(state='normal')
            # Set default value if empty
            if not self.keywords_entry.get():
                self.keywords_entry.insert(0, self.default_values['keywords'])
        else:
            self.keywords_entry.config(state='disabled')
            self.keywords_import_btn.config(state='disabled')

    def toggle_symbols_entry(self, *args):
        """Toggle symbols entries and import buttons based on checkbox state"""
        # No need to create a separate button for Remove Symbols
        # The main Process Files button will handle this feature
        pass

    def remove_symbols(self, file_path=None):
        """Remove symbols from selected columns in Excel files"""
        # Ask user to select file if not provided
        if file_path is None:
            file_path = filedialog.askopenfilename(
                title="Select Excel File",
                filetypes=(("Excel files", "*.xlsx;*.xls"), ("All files", "*.*"))
            )
        
        if not file_path:
            return
            
        try:
            # Get sheet names
            excel_file = pd.ExcelFile(file_path)
            sheets = excel_file.sheet_names
            
            # Create sheet selection window
            sheet_window = Toplevel(self.data_tools_window)
            sheet_window.title("Select Sheets")
            sheet_window.geometry("400x350")
            sheet_window.transient(self.data_tools_window)
            sheet_window.grab_set()
            
            # Add progress bar
            progress = ttk.Progressbar(sheet_window, orient="horizontal", length=300, mode="determinate")
            progress.pack(pady=5)
            
            # Add status label
            status_label = Label(sheet_window, text="Ready to process")
            status_label.pack()
            
            # Create a frame for the buttons
            button_frame = Frame(sheet_window)
            button_frame.pack(pady=5)
            
            # Create scrollable area for checkboxes
            canvas = Canvas(sheet_window)
            scrollbar = Scrollbar(sheet_window, orient="vertical", command=canvas.yview)
            scrollable_frame = Frame(canvas)
            
            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            
            # Add select all/none buttons
            all_var = BooleanVar(value=True)
            
            def toggle_all():
                state = all_var.get()
                for var in sheet_vars.values():
                    var.set(state)
            
            # Dictionary to store sheet variables
            sheet_vars = {}
            
            # Create checkboxes for each sheet
            selected_sheets = []
            Label(scrollable_frame, text="Select Sheets:", font=('Arial', 10, 'bold')).pack(anchor=W)
            for sheet in sheets:
                var = BooleanVar(value=True)
                Checkbutton(scrollable_frame, text=sheet, variable=var).pack(anchor=W)
                selected_sheets.append((sheet, var))
                sheet_vars[sheet] = var
            
            def process_sheets():
                # Get selected sheets
                selected = [sheet for sheet, var in selected_sheets if var.get()]
                
                if not selected:
                    messagebox.showwarning("No Sheets Selected", 
                        "Please select at least one sheet!",
                        parent=sheet_window)
                    return
                
                # Update status
                status_label.config(text="Loading sheets...")
                progress['value'] = 25
                sheet_window.update()
                
                try:
                    # Read selected sheets
                    dfs = []
                    for sheet in selected:
                        df = pd.read_excel(file_path, sheet_name=sheet)
                        dfs.append(df)
                    
                    # Combine sheets if multiple
                    if len(dfs) > 1:
                        df = pd.concat(dfs, ignore_index=True)
                    else:
                        df = dfs[0]
                    
                    status_label.config(text="Sheets loaded!")
                    progress['value'] = 50
                    sheet_window.update()
                    
                    sheet_window.destroy()
                    
                    # Show column selection window
                    show_column_selection(df, dfs)
                    
                except Exception as e:
                    messagebox.showerror("Error", f"An error occurred while loading sheets: {str(e)}", 
                                       parent=sheet_window)
                    return
            
            # Add buttons
            select_all_btn = Button(button_frame, text="Select All", 
                                  command=lambda: [all_var.set(True), toggle_all()])
            select_all_btn.pack(side=LEFT, padx=5)
            
            select_none_btn = Button(button_frame, text="Uncheck All", 
                                   command=lambda: [all_var.set(False), toggle_all()])
            select_none_btn.pack(side=LEFT, padx=5)
            
            process_btn = Button(button_frame, text="Process", command=process_sheets)
            process_btn.pack(side=LEFT, padx=5)
            
            def show_column_selection(df, dfs_list):
                # Show column selection window
                col_window = Toplevel(self.data_tools_window)
                col_window.title("Select Columns for Symbol Removal")
                col_window.geometry("400x450")
                col_window.transient(self.data_tools_window)
                col_window.grab_set()
                
                # Add progress bar
                progress = ttk.Progressbar(col_window, orient="horizontal", length=300, mode="determinate")
                progress.pack(pady=5)
                
                # Add status label
                status_label = Label(col_window, text="Select columns for symbol removal")
                status_label.pack()
                
                # Create a frame for the buttons
                button_frame = Frame(col_window)
                button_frame.pack(pady=5)
                
                # Create scrollable area for checkboxes
                canvas = Canvas(col_window)
                scrollbar = Scrollbar(col_window, orient="vertical", command=canvas.yview)
                scrollable_frame = Frame(canvas)
                
                scrollable_frame.bind(
                    "<Configure>",
                    lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
                )
                
                canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
                canvas.configure(yscrollcommand=scrollbar.set)
                
                canvas.pack(side="left", fill="both", expand=True)
                scrollbar.pack(side="right", fill="y")
                
                # Add select all/none buttons
                all_var = BooleanVar(value=True)
                
                def toggle_all():
                    state = all_var.get()
                    for _, var in selected_cols:
                        var.set(state)
                
                # Create checkboxes for each column
                selected_cols = []
                
                # Add column checkboxes
                Label(scrollable_frame, text="Select Columns:", font=('Arial', 10, 'bold')).pack(anchor=W)
                for col in df.columns:
                    var = BooleanVar(value=True)
                    Checkbutton(scrollable_frame, text=col, variable=var).pack(anchor=W)
                    selected_cols.append((col, var))
                
                def process():
                    # Disable buttons during processing
                    process_btn.config(state=DISABLED)
                    select_all_btn.config(state=DISABLED)
                    select_none_btn.config(state=DISABLED)
                    
                    # Get selected columns
                    selected = [col for col, var in selected_cols if var.get()]
                    
                    if not selected:
                        messagebox.showwarning("No Columns Selected", 
                            "Please select at least one column!",
                            parent=col_window)
                        # Re-enable buttons
                        process_btn.config(state=NORMAL)
                        select_all_btn.config(state=NORMAL)
                        select_none_btn.config(state=NORMAL)
                        return
                    
                    # Create symbol entry window
                    symbol_window = Toplevel(col_window)
                    symbol_window.title("Enter Symbols to Remove")
                    symbol_window.geometry("380x450")
                    symbol_window.transient(col_window)
                    symbol_window.grab_set()
                    
                    # Apply dark mode if active
                    if self.dark_mode.get():
                        colors = self.color_schemes["dark"]
                        symbol_window.configure(bg=colors["bg"])
                    else:
                        colors = self.color_schemes["light"]
                    
                    # Add description
                    Label(symbol_window, text="Enter symbols to remove (separate with spaces):",
                         bg=colors["bg"] if self.dark_mode.get() else None,
                         fg=colors["fg"] if self.dark_mode.get() else None).pack(pady=(5, 0), anchor=W, padx=5)
                    
                    # Add example
                    example_text = "Example: @ # $ % ^ & * ( ) , . - _ = + [ ] { } | \\ / : ; ' \" < >"
                    Label(symbol_window, text=example_text,
                         bg=colors["bg"] if self.dark_mode.get() else None,
                         fg=colors["fg"] if self.dark_mode.get() else None).pack(anchor=W, padx=5, pady=(2, 0))
                    
                    # Add text entry for symbols
                    symbol_frame = Frame(symbol_window, 
                                       bg=colors["bg"] if self.dark_mode.get() else None)
                    symbol_frame.pack(pady=(2, 5), fill=X, padx=5)
                    
                    symbol_entry = Text(symbol_frame, height=4, width=40,
                                      bg=colors["text_bg"] if self.dark_mode.get() else None,
                                      fg=colors["text_fg"] if self.dark_mode.get() else None,
                                      insertbackground=colors["fg"] if self.dark_mode.get() else None)
                    symbol_entry.pack(fill=X)
                    
                    # Default symbols separated by spaces
                    default_symbols = "@ # $ % ^ & * ( ) , . - _"
                    symbol_entry.insert(END, default_symbols)
                    
                    # Add scrollbar
                    scrollbar = Scrollbar(symbol_frame, command=symbol_entry.yview)
                    scrollbar.pack(side=RIGHT, fill=Y)
                    symbol_entry.config(yscrollcommand=scrollbar.set)
                    
                    # Add checkboxes for additional options
                    options_frame = Frame(symbol_window,
                                        bg=colors["bg"] if self.dark_mode.get() else None)
                    options_frame.pack(fill=X, padx=5, pady=2)
                    
                    remove_spaces_var = BooleanVar(value=False)
                    remove_spaces_cb = Checkbutton(options_frame, text="Remove spaces", 
                                                 variable=remove_spaces_var,
                                                 bg=colors["bg"] if self.dark_mode.get() else None,
                                                 fg=colors["fg"] if self.dark_mode.get() else None,
                                                 selectcolor=colors["text_bg"] if self.dark_mode.get() else None)
                    remove_spaces_cb.pack(anchor=W, pady=1)
                    
                    remove_numbers_var = BooleanVar(value=False)
                    remove_numbers_cb = Checkbutton(options_frame, text="Remove numbers", 
                                                  variable=remove_numbers_var,
                                                  bg=colors["bg"] if self.dark_mode.get() else None,
                                                  fg=colors["fg"] if self.dark_mode.get() else None,
                                                  selectcolor=colors["text_bg"] if self.dark_mode.get() else None)
                    remove_numbers_cb.pack(anchor=W, pady=1)
                    
                    remove_letters_var = BooleanVar(value=False)
                    remove_letters_cb = Checkbutton(options_frame, text="Remove letters", 
                                                  variable=remove_letters_var,
                                                  bg=colors["bg"] if self.dark_mode.get() else None,
                                                  fg=colors["fg"] if self.dark_mode.get() else None,
                                                  selectcolor=colors["text_bg"] if self.dark_mode.get() else None)
                    remove_letters_cb.pack(anchor=W, pady=1)
                    
                    # Add status label
                    status_frame = Frame(symbol_window,
                                       bg=colors["bg"] if self.dark_mode.get() else None)
                    status_frame.pack(fill=X, pady=2, padx=5)
                    
                    # Remove empty label for spacing to make the window more compact
                    
                    symbol_status_label = Label(symbol_window, text="Ready to process",
                                              bg=colors["bg"] if self.dark_mode.get() else None,
                                              fg=colors["fg"] if self.dark_mode.get() else None)
                    symbol_status_label.pack(pady=2)
                    
                    # Add process button frame
                    button_frame = Frame(symbol_window,
                                       bg=colors["bg"] if self.dark_mode.get() else None)
                    button_frame.pack(pady=3)
                    
                    def process_symbols():
                        try:
                            # Get symbols from entry
                            symbols_to_remove = symbol_entry.get("1.0", END).strip()
                            
                            # Update status
                            symbol_status_label.config(text="Processing...")
                            symbol_window.update()
                            
                            # Make a copy of the dataframe
                            df_clean = df.copy()
                            
                            # Build the characters to remove
                            chars_to_remove = symbols_to_remove.replace(" ", "") # Remove spaces between symbols
                            
                            # Add spaces if option selected
                            if remove_spaces_var.get():
                                chars_to_remove += " "
                            
                            # Add numbers if option selected
                            if remove_numbers_var.get():
                                chars_to_remove += "0123456789"
                            
                            # Add letters if option selected
                            if remove_letters_var.get():
                                chars_to_remove += "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
                            
                            # Process each selected column to remove symbols
                            for col in selected:
                                if col in df_clean.columns and df_clean[col].dtype == 'object':
                                    # Create a translation table for removing symbols
                                    translator = str.maketrans('', '', chars_to_remove)
                                    # Apply to each value in the column
                                    df_clean[col] = df_clean[col].astype(str).apply(
                                        lambda x: x.translate(translator) if pd.notna(x) else x
                                    )
                            
                            # Update status
                            symbol_status_label.config(text="Preparing to save...")
                            symbol_window.update()
                            
                            # Save the processed file
                            output_file = filedialog.asksaveasfilename(
                                title="Save Processed File",
                                defaultextension=".xlsx",
                                filetypes=(("Excel files", "*.xlsx"), ("All files", "*.*")),
                                parent=symbol_window
                            )
                            
                            if output_file:
                                # Save with center alignment
                                with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                                    df_clean.to_excel(writer, index=False)
                                    worksheet = writer.sheets['Sheet1']
                                    self.apply_center_alignment(worksheet)
                                
                                # Show results
                                result = f"Removed symbols from {len(selected)} columns.\n"
                                result += "Processed columns: " + ", ".join(selected)
                                
                                messagebox.showinfo("Success", result, parent=symbol_window)
                                symbol_window.destroy()
                                col_window.destroy()
                            else:
                                symbol_status_label.config(text="Ready to process")
                        
                        except Exception as e:
                            messagebox.showerror("Error", f"An error occurred: {str(e)}", parent=symbol_window)
                            symbol_status_label.config(text="Ready to process")
                    
                    process_symbols_btn = Button(button_frame, text="Process", 
                                               command=process_symbols,
                                               bg=colors["button_bg"] if self.dark_mode.get() else None,
                                               fg=colors["button_fg"] if self.dark_mode.get() else None)
                    process_symbols_btn.pack(padx=5)
                    
                    # Wait for window to close
                    symbol_window.wait_window()
                    
                    # Re-enable buttons if window was cancelled
                    if 'symbol_window' in locals() and symbol_window.winfo_exists():
                        symbol_window.destroy()
                    
                    process_btn.config(state=NORMAL)
                    select_all_btn.config(state=NORMAL)
                    select_none_btn.config(state=NORMAL)
                
                # Add buttons
                select_all_btn = Button(button_frame, text="Select All", 
                                      command=lambda: [all_var.set(True), toggle_all()])
                select_all_btn.pack(side=LEFT, padx=5)
                
                select_none_btn = Button(button_frame, text="Uncheck All", 
                                       command=lambda: [all_var.set(False), toggle_all()])
                select_none_btn.pack(side=LEFT, padx=5)
                
                process_btn = Button(button_frame, text="Process", command=process)
                process_btn.pack(side=LEFT, padx=5)
            
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
            return

    def toggle_column_order_entry(self, *args):
        """Toggle custom column order feature"""
        if self.auto_arrange_columns_var.get():
            # Create a button to launch the custom column order window if it doesn't exist
            if not hasattr(self, 'arrange_columns_btn'):
                self.arrange_columns_btn = ttk.Button(
                    self.data_tools_window,
                    text="Arrange Columns",
                    command=self.custom_column_order
                )
                self.arrange_columns_btn.grid(row=7, column=1, padx=5, pady=2)
        else:
            # Remove the arrange columns button when unchecked
            if hasattr(self, 'arrange_columns_btn'):
                self.arrange_columns_btn.destroy()
                self.arrange_columns_btn = None

    def custom_column_order(self):
        """Handle custom column order with drag and drop interface"""
        try:
            # Get selected files first
            file_paths = filedialog.askopenfilenames(
                title="Select Excel Files",
                filetypes=(("Excel files", "*.xlsx;*.xls"), ("All files", "*.*"))
            )
            
            if not file_paths:
                return
                
            # Create sheet selection window
            sheet_window = Toplevel(self.data_tools_window)
            sheet_window.title("Select Sheets")
            sheet_window.geometry("400x450")
            sheet_window.transient(self.data_tools_window)
            sheet_window.grab_set()
            
            # Add progress bar
            progress = ttk.Progressbar(sheet_window, orient="horizontal", length=300, mode="determinate")
            progress.pack(pady=5)
            
            # Add status label
            status_label = Label(sheet_window, text="Select sheets to process")
            status_label.pack()
            
            # Create a frame for the buttons
            button_frame = Frame(sheet_window)
            button_frame.pack(pady=5)
            
            # Create scrollable area for checkboxes
            canvas = Canvas(sheet_window)
            scrollbar = Scrollbar(sheet_window, orient="vertical", command=canvas.yview)
            scrollable_frame = Frame(canvas)
            
            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            
            # Add select all/none buttons
            all_var = BooleanVar(value=True)
            
            def toggle_all():
                state = all_var.get()
                for var in sheet_vars.values():
                    var.set(state)
            
            # Create checkboxes for each sheet in each file
            sheet_vars = {}
            for file_path in file_paths:
                try:
                    excel = pd.ExcelFile(file_path)
                    Label(scrollable_frame, 
                          text=f"File: {os.path.basename(file_path)}", 
                          font=('Arial', 10, 'bold')).pack(anchor=W, pady=(10,0))
                    
                    for sheet in excel.sheet_names:
                        var = BooleanVar(value=True)
                        Checkbutton(scrollable_frame, text=sheet, variable=var).pack(anchor=W)
                        sheet_vars[(file_path, sheet)] = var
                        
                except Exception as e:
                    messagebox.showerror("Error", f"Error reading file {os.path.basename(file_path)}: {str(e)}")
                    continue
            
            def process_sheets():
                # Get selected sheets
                selected_sheets = {file_path: [] for file_path in file_paths}
                for (file_path, sheet), var in sheet_vars.items():
                    if var.get():
                        selected_sheets[file_path].append(sheet)
                
                if not any(sheets for sheets in selected_sheets.values()):
                    messagebox.showwarning("No Sheets Selected", 
                        "Please select at least one sheet to process!",
                        parent=sheet_window)
                    return
                
                # Update status
                status_label.config(text="Loading columns...")
                progress['value'] = 50
                sheet_window.update()
                
                try:
                    # Get all unique columns from selected sheets
                    all_columns = set()
                    for file_path, sheets in selected_sheets.items():
                        for sheet in sheets:
                            df = pd.read_excel(file_path, sheet_name=sheet, nrows=0)
                            all_columns.update(df.columns)
                    
                    if not all_columns:
                        messagebox.showerror("Error", "No columns found in selected sheets!", parent=sheet_window)
                        return
                    
                    sheet_window.destroy()
                    
                    # Show column ordering window
                    show_column_ordering(selected_sheets, list(all_columns))
                    
                except Exception as e:
                    messagebox.showerror("Error", f"Error loading columns: {str(e)}", parent=sheet_window)
                    return
            
            def show_column_ordering(selected_sheets, columns):
                # Create column ordering window
                col_window = Toplevel(self.data_tools_window)
                col_window.title("Arrange Columns")
                col_window.geometry("500x600")
                col_window.transient(self.data_tools_window)
                col_window.grab_set()
                
                # Add progress bar
                progress = ttk.Progressbar(col_window, orient="horizontal", length=300, mode="determinate")
                progress.pack(pady=5)
                
                # Add status label
                status_label = Label(col_window, text="Arrange columns in desired order")
                status_label.pack()
                
                # Add instruction label for better user guidance
                instruction_label = Label(col_window, text="Drag columns to reorder or use the Move Up/Down buttons", font=('Arial', 9, 'italic'))
                instruction_label.pack(pady=(0, 10))
                
                # Create frame for column list
                columns_frame = Frame(col_window)
                columns_frame.pack(fill=BOTH, expand=True, padx=10, pady=5)
                
                # Create listbox for columns
                columns_listbox = Listbox(columns_frame, selectmode=SINGLE, height=20, font=('Arial', 10))
                columns_listbox.pack(side=LEFT, fill=BOTH, expand=True)
                
                # Add scrollbar for listbox
                listbox_scrollbar = Scrollbar(columns_frame, orient="vertical", command=columns_listbox.yview)
                listbox_scrollbar.pack(side=RIGHT, fill=Y)
                columns_listbox.config(yscrollcommand=listbox_scrollbar.set)
                
                # Insert columns into listbox
                for col in columns:
                    columns_listbox.insert(END, col)
                
                def move_up():
                    sel = columns_listbox.curselection()
                    if not sel:
                        return
                    pos = sel[0]
                    if pos == 0:
                        return
                    text = columns_listbox.get(pos)
                    columns_listbox.delete(pos)
                    columns_listbox.insert(pos-1, text)
                    columns_listbox.selection_set(pos-1)
                    # Ensure the selected item is visible
                    columns_listbox.see(pos-1)
                
                def move_down():
                    sel = columns_listbox.curselection()
                    if not sel:
                        return
                    pos = sel[0]
                    if pos == columns_listbox.size()-1:
                        return
                    text = columns_listbox.get(pos)
                    columns_listbox.delete(pos)
                    columns_listbox.insert(pos+1, text)
                    columns_listbox.selection_set(pos+1)
                    # Ensure the selected item is visible
                    columns_listbox.see(pos+1)
                
                def process_columns():
                    try:
                        # Update status
                        status_label.config(text="Processing...")
                        progress['value'] = 50
                        col_window.update()
                        
                        # Disable buttons during processing
                        process_btn.config(state=DISABLED)
                        move_up_btn.config(state=DISABLED)
                        move_down_btn.config(state=DISABLED)
                        
                        # Get the column order
                        column_order = list(columns_listbox.get(0, END))
                        
                        # Store the column order
                        self.column_order = column_order
                        
                        # Process the files with the new column order
                        self.process_files_with_column_order(selected_sheets)
                        
                        # Close the window
                        col_window.destroy()
                        
                    except Exception as e:
                        messagebox.showerror("Error", f"Error processing columns: {str(e)}", parent=col_window)
                        # Re-enable buttons
                        process_btn.config(state=NORMAL)
                        move_up_btn.config(state=NORMAL)
                        move_down_btn.config(state=NORMAL)
                        status_label.config(text="Error processing columns")
                        progress['value'] = 0
                        return
                
                # Enable drag and drop for listbox
                def on_drag_start(event):
                    widget = event.widget
                    widget.drag_start = widget.nearest(event.y)
                
                def on_drag_motion(event):
                    widget = event.widget
                    if hasattr(widget, 'drag_start'):
                        current = widget.nearest(event.y)
                        if current != widget.drag_start:
                            item = widget.get(widget.drag_start)
                            widget.delete(widget.drag_start)
                            widget.insert(current, item)
                            widget.drag_start = current
                            widget.selection_set(current)
                            # Ensure the selected item is visible
                            widget.see(current)
                
                # Bind drag and drop events
                columns_listbox.bind('<Button-1>', on_drag_start)
                columns_listbox.bind('<B1-Motion>', on_drag_motion)
                
                # Add control buttons with better styling and store references
                move_up_btn = Button(buttons_frame, text="Move Up", command=move_up, width=10)
                move_up_btn.pack(side=LEFT, padx=5)
                
                move_down_btn = Button(buttons_frame, text="Move Down", command=move_down, width=10)
                move_down_btn.pack(side=LEFT, padx=5)
                
                process_btn = Button(buttons_frame, text="Process", command=process_columns, width=10)
                process_btn.pack(side=LEFT, padx=5)
            
            # Add buttons to sheet selection window
            select_all_btn = Button(button_frame, text="Select All", 
                                  command=lambda: [all_var.set(True), toggle_all()])
            select_all_btn.pack(side=LEFT, padx=5)
            
            select_none_btn = Button(button_frame, text="Uncheck All", 
                                   command=lambda: [all_var.set(False), toggle_all()])
            select_none_btn.pack(side=LEFT, padx=5)
            
            process_btn = Button(button_frame, text="Next", command=process_sheets)
            process_btn.pack(side=LEFT, padx=5)
            
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
            return

    def apply_left_alignment(self, df):
        """Helper method to ensure all columns are left-aligned"""
        # Convert all columns to string and strip whitespace
        for col in df.columns:
            df[col] = df[col].astype(str).str.strip()
        return df

    def apply_center_alignment(self, worksheet):
        """Apply center alignment to all cells in the worksheet"""
        for col in worksheet.columns:
            worksheet.column_dimensions[col[0].column_letter].alignment = openpyxl.styles.Alignment(horizontal='center')
            for cell in col:
                cell.alignment = openpyxl.styles.Alignment(horizontal='center')

    def process_files(self):
        """Process the selected Excel files based on user choices"""
        # First check if only custom column order is selected
        if self.auto_arrange_columns_var.get() and not any([
            self.merge_var.get(),
            self.remove_duplicates_var.get(),
            self.remove_no_keyword_var.get(),
            self.remove_match_keyword_var.get(),
            self.remove_symbols_var.get(),
            self.remove_data_var.get(),
            self.remove_blank_rows_var.get(),
            self.auto_arrange_all_columns_var.get(),
            self.separate_by_timezone_var.get()
        ]):
            # If only custom column order is selected, use its dedicated interface
            self.custom_column_order()
            return
            
        # Check for Remove Data specifically to handle it properly
        if self.remove_data_var.get():
            # Directly call the remove_data method
            self.remove_data()
            return
            
        # Check for Separate by Timezone feature
        if self.separate_by_timezone_var.get():
            # Directly call the separate_by_timezone method
            self.separate_by_timezone()
            return
            
        # Otherwise, proceed with normal file processing
        # Determine the appropriate title for the file dialog based on selected features
        dialog_title = "Select Excel File"
        
        # Only mention merging if that feature is selected
        if self.merge_var.get():
            dialog_title = "Select Excel Files (Select multiple for merging)"
        elif self.remove_symbols_var.get():
            dialog_title = "Select Excel File for Symbol Removal"
        elif self.remove_duplicates_var.get():
            dialog_title = "Select Excel File for Duplicate Removal"
        elif self.remove_blank_rows_var.get():
            dialog_title = "Select Excel File for Blank Row Removal"
        elif self.auto_arrange_all_columns_var.get():
            dialog_title = "Select Excel File for Column Arrangement"
        elif self.separate_by_timezone_var.get():
            dialog_title = "Select Excel File for Timezone Separation"
            
        file_paths = filedialog.askopenfilenames(
            title=dialog_title,
            filetypes=(("Excel files", "*.xlsx;*.xls"), ("All files", "*.*"))
        )
        
        if not file_paths:
            messagebox.showerror("Error", "No valid files to process! Please select at least one Excel file.")
            return
        
        # Then check if any features are selected
        selected_features = [
            (self.merge_var.get(), "Merge Files"),
            (self.remove_duplicates_var.get(), "Remove Duplicates"),
            (self.remove_no_keyword_var.get(), "Remove Data Without Keywords"),
            (self.remove_match_keyword_var.get(), "Remove Data Matching Keywords"),
            (self.remove_symbols_var.get(), "Remove Symbols"),
            (self.auto_arrange_columns_var.get(), "Custom Column Order"),
            (self.remove_blank_rows_var.get(), "Remove Blank Rows"),
            (self.auto_arrange_all_columns_var.get(), "Auto Arrange All Columns")
        ]
        
        if not any(feature[0] for feature in selected_features):
            messagebox.showinfo(
                "No Features Selected",
                "Please select at least one feature to process.\n\nAvailable features:\n" +
                "\n".join(f"• {feature[1]}" for feature in selected_features)
            )
            return
            
        try:
            def process_in_background():
                try:
                    def process_selected_sheets(selected_sheets):
                        # Read selected sheets from files
                        dfs = []
                        for file_path, sheets in selected_sheets.items():
                            for sheet in sheets:
                                try:
                                    df = pd.read_excel(file_path, sheet_name=sheet)
                                    if df.empty:
                                        messagebox.showwarning("Warning", 
                                            f"Sheet '{sheet}' in file {os.path.basename(file_path)} is empty!")
                                        continue
                                    print(f"\nColumns found in {file_path}, sheet {sheet}:")
                                    print(df.columns.tolist())
                                    dfs.append(df)
                                except Exception as e:
                                    messagebox.showerror("Error", 
                                        f"Failed to read sheet '{sheet}' from file {os.path.basename(file_path)}: {str(e)}")
                                    continue
                        
                        if not dfs:
                            messagebox.showerror("Error", "No valid data found in the selected sheets!")
                            return
                        
                        # Process only selected features in order
                        combined_df = pd.concat(dfs, ignore_index=True) if len(dfs) > 1 else dfs[0]
                        
                        if self.auto_arrange_all_columns_var.get():
                            try:
                                # Use AI-enhanced method instead to incorporate the feature selections
                                combined_df = self.auto_arrange_all_columns_with_ai(combined_df)
                                print("Auto-arranged all columns with center alignment")
                            except ValueError as ve:
                                messagebox.showerror("Column Error", str(ve))
                                return
                            except Exception as e:
                                messagebox.showerror("Error", f"Error arranging columns: {str(e)}")
                                return
                        
                        # Save the processed file with center alignment
                        output_file = filedialog.asksaveasfilename(
                            title="Save Processed File",
                            defaultextension=".xlsx",
                            filetypes=(("Excel files", "*.xlsx"), ("All files", "*.*"))
                        )
                        
                        if output_file:
                            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                                combined_df.to_excel(writer, index=False)
                                worksheet = writer.sheets['Sheet1']
                                self.apply_center_alignment(worksheet)
                            
                            messagebox.showinfo("Success", 
                                f"File processed successfully!\n\n"
                                f"Applied features:\n" +
                                "\n".join(f"• {feature[1]}" for feature in selected_features if feature[0]) +
                                f"\n\nTotal records: {len(combined_df)}")
                    
                    # For Auto Arrange All Columns, show sheet selection first
                    if self.auto_arrange_all_columns_var.get():
                        # First show features selection window
                        features_window = Toplevel(self.data_tools_window)
                        features_window.title("Select Features to Use")
                        features_window.geometry("450x450")
                        features_window.transient(self.data_tools_window)
                        features_window.grab_set()
                        
                        # Add protocol handler for window close (X button)
                        def on_close():
                            features_window.destroy()
                            # Set a flag to indicate cancellation
                            self.features_canceled = True
                        
                        features_window.protocol("WM_DELETE_WINDOW", on_close)
                        
                        # Create a frame for the title and instructions
                        title_frame = Frame(features_window)
                        title_frame.pack(fill=X, padx=10, pady=10)
                        
                        Label(title_frame, text="Select Processing Features", 
                             font=('Arial', 12, 'bold')).pack(anchor=W)
                        Label(title_frame, text="Choose which features to use during processing:",
                             font=('Arial', 10)).pack(anchor=W, pady=(5, 0))
                        
                        # Create a frame for the feature options
                        options_frame = Frame(features_window)
                        options_frame.pack(fill=BOTH, expand=True, padx=20, pady=10)
                        
                        # Create feature variables
                        use_normal_process_var = BooleanVar(value=True)
                        use_web_verify_var = BooleanVar(value=False)
                        use_ai_process_var = BooleanVar(value=False)
                        use_transformer_var = BooleanVar(value=False)
                        use_geocoding_var = BooleanVar(value=False)
                        
                        # Add feature checkboxes
                        Checkbutton(options_frame, text="Use Normal Processing", 
                                  variable=use_normal_process_var, font=('Arial', 10)).pack(anchor=W, pady=5)
                        Label(options_frame, text="      Standard column organization without special features", 
                              font=('Arial', 8), fg='gray').pack(anchor=W)
                        
                        Checkbutton(options_frame, text="Use Web Verification for Business Info", 
                                  variable=use_web_verify_var, font=('Arial', 10)).pack(anchor=W, pady=5)
                        Label(options_frame, text="      Verify & enhance business information with web search results", 
                              font=('Arial', 8), fg='gray').pack(anchor=W)
                        
                        Checkbutton(options_frame, text="Use AI for Column Arrangement", 
                                  variable=use_ai_process_var, font=('Arial', 10)).pack(anchor=W, pady=5)
                        Label(options_frame, text="      Use advanced AI features to intelligently organize columns", 
                              font=('Arial', 8), fg='gray').pack(anchor=W)
                        
                        Checkbutton(options_frame, text="Use Sentence Transformers", 
                                  variable=use_transformer_var, font=('Arial', 10)).pack(anchor=W, pady=5)
                        Label(options_frame, text="      Use AI to standardize company names and addresses", 
                              font=('Arial', 8), fg='gray').pack(anchor=W)
                        
                        Checkbutton(options_frame, text="Use Geocoding for Address Verification", 
                                  variable=use_geocoding_var, font=('Arial', 10)).pack(anchor=W, pady=5)
                        Label(options_frame, text="      Standardize addresses using OpenStreetMap geocoding", 
                              font=('Arial', 8), fg='gray').pack(anchor=W)
                        
                        # Create a frame for the buttons
                        button_frame = Frame(features_window)
                        button_frame.pack(side=BOTTOM, pady=15)
                        
                        # Add continue button
                        def continue_to_sheets():
                            # Store the selected feature options in the main class
                            self.temp_use_web_verify = use_web_verify_var.get()
                            self.temp_use_ai_process = use_ai_process_var.get()
                            self.temp_use_transformer = use_transformer_var.get()
                            self.temp_use_geocoding = use_geocoding_var.get()
                            
                            # Clear the cancellation flag
                            self.features_canceled = False
                            
                            # Close the features window
                            features_window.destroy()
                        
                        continue_btn = Button(button_frame, text="Continue to Sheet Selection", 
                                           command=continue_to_sheets, width=25)
                        continue_btn.pack()
                        
                        # Wait for features window to close
                        features_window.wait_window()
                        
                        # Check if the operation was canceled
                        if hasattr(self, 'features_canceled') and self.features_canceled:
                            return
                        
                        # Create sheet selection window
                        sheet_window = Toplevel(self.data_tools_window)
                        sheet_window.title("Select Sheets to Process")
                        sheet_window.geometry("400x450")
                        sheet_window.transient(self.data_tools_window)
                        sheet_window.grab_set()
                        
                        # Add progress bar
                        progress = ttk.Progressbar(sheet_window, orient="horizontal", length=300, mode="determinate")
                        progress.pack(pady=5)
                        
                        # Add status label
                        status_label = Label(sheet_window, text="Select sheets to process")
                        status_label.pack()
                        
                        # Create a frame for the buttons
                        button_frame = Frame(sheet_window)
                        button_frame.pack(pady=5)
                        
                        # Create scrollable area for checkboxes
                        canvas = Canvas(sheet_window)
                        scrollbar = Scrollbar(sheet_window, orient="vertical", command=canvas.yview)
                        scrollable_frame = Frame(canvas)
                        
                        scrollable_frame.bind(
                            "<Configure>",
                            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
                        )
                        
                        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
                        canvas.configure(yscrollcommand=scrollbar.set)
                        
                        canvas.pack(side="left", fill="both", expand=True)
                        scrollbar.pack(side="right", fill="y")
                        
                        # Add select all/none buttons
                        all_var = BooleanVar(value=True)
                        
                        def toggle_all():
                            state = all_var.get()
                            for var in sheet_vars.values():
                                var.set(state)
                        
                        # Dictionary to store sheet variables
                        sheet_vars = {}
                        
                        # Add checkboxes for each sheet in each file
                        for file_path in file_paths:
                            Label(scrollable_frame, text=f"File: {os.path.basename(file_path)}", 
                                  font=('Arial', 10, 'bold')).pack(anchor=W, pady=(10, 5))
                            
                            try:
                                # Get sheet names
                                xl = pd.ExcelFile(file_path)
                                for sheet in xl.sheet_names:
                                    var = BooleanVar(value=True)
                                    Checkbutton(scrollable_frame, text=sheet, variable=var).pack(anchor=W)
                                    sheet_vars[(file_path, sheet)] = var
                            except Exception as e:
                                messagebox.showerror("Error", f"Error reading sheets from {os.path.basename(file_path)}: {str(e)}")
                                continue
                        
                        def process_sheets():
                            # Get selected sheets
                            selected_sheets = {file_path: [] for file_path in file_paths}
                            for (file_path, sheet), var in sheet_vars.items():
                                if var.get():
                                    selected_sheets[file_path].append(sheet)
                            
                            if not any(sheets for sheets in selected_sheets.values()):
                                messagebox.showwarning("No Sheets Selected", 
                                    "Please select at least one sheet to process!",
                                    parent=sheet_window)
                                return
                            
                            sheet_window.destroy()
                            
                            # Process the selected sheets
                            process_selected_sheets(selected_sheets)
                        
                        # Add buttons
                        select_all_btn = Button(button_frame, text="Select All", 
                                              command=lambda: [all_var.set(True), toggle_all()])
                        select_all_btn.pack(side=LEFT, padx=5)
                        
                        select_none_btn = Button(button_frame, text="Uncheck All", 
                                               command=lambda: [all_var.set(False), toggle_all()])
                        select_none_btn.pack(side=LEFT, padx=5)
                        
                        process_btn = Button(button_frame, text="Process", command=process_sheets)
                        process_btn.pack(side=LEFT, padx=5)
                        
                        # Wait for sheet selection window to close
                        sheet_window.wait_window()
                        return
                    
                    # Read all files if not using Auto Arrange All Columns
                    dfs = []
                    for file in file_paths:
                        try:
                            df = pd.read_excel(file)
                            if df.empty:
                                messagebox.showwarning("Warning", f"File {os.path.basename(file)} is empty!")
                                continue
                            print(f"\nColumns found in {file}:")
                            print(df.columns.tolist())
                            dfs.append(df)
                        except Exception as e:
                            messagebox.showerror("Error", f"Failed to read file {os.path.basename(file)}: {str(e)}")
                            continue
                    
                    if not dfs:
                        messagebox.showerror("Error", "No valid data found in the selected files!")
                        return
                        
                    # Process only selected features in order
                    combined_df = dfs[0]
                    
                    # Merge files if selected and multiple files exist
                    if self.merge_var.get() and len(file_paths) > 1:
                        combined_df = pd.concat(dfs, ignore_index=True)
                        print("Merged files successfully")
                    
                    # Process blank rows if selected
                    if self.remove_blank_rows_var.get():
                        # Instead of using process_blank_rows, use the new remove_blank_rows method
                        if file_paths and len(file_paths) > 0:
                            self.remove_blank_rows(file_paths[0])  # Pass the first selected file
                        else:
                            self.remove_blank_rows()  # Original call with no file
                        return  # Return as remove_blank_rows handles its own flow
                    
                    # If remove data is selected, call the remove_data method
                    if self.remove_data_var.get():
                        # Call the new remove_data method
                        if file_paths and len(file_paths) > 0:
                            self.remove_data(file_paths[0])  # Pass the first selected file
                        else:
                            self.remove_data()  # Original call with no file
                        return  # Return as remove_data handles its own flow
                    
                    # If remove symbols is selected, directly call the remove_symbols method
                    if self.remove_symbols_var.get():
                        # Instead of processing here, call the dedicated method
                        if file_paths and len(file_paths) > 0:
                            self.remove_symbols(file_paths[0])  # Pass the first selected file
                        else:
                            self.remove_symbols()  # Original call with no file
                        return  # Return as remove_symbols handles its own flow
                    
                    if self.auto_arrange_all_columns_var.get():
                        try:
                            combined_df = self.auto_arrange_all_columns(combined_df)
                            print("Auto-arranged all columns with center alignment")
                        except Exception as e:
                            messagebox.showerror("Error", f"Error arranging columns: {str(e)}")
                            return
                    
                    # Save the processed file with center alignment
                    output_file = filedialog.asksaveasfilename(
                        title="Save Processed File",
                        defaultextension=".xlsx",
                        filetypes=(("Excel files", "*.xlsx"), ("All files", "*.*"))
                    )
                    
                    if output_file:
                        with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                            combined_df.to_excel(writer, index=False)
                            worksheet = writer.sheets['Sheet1']
                            self.apply_center_alignment(worksheet)
                        
                        messagebox.showinfo("Success", 
                            f"File processed successfully!\n\n"
                            f"Applied features:\n" +
                            "\n".join(f"• {feature[1]}" for feature in selected_features if feature[0]) +
                            f"\n\nTotal records: {len(combined_df)}")
                
                except Exception as e:
                    messagebox.showerror("Error", f"An error occurred: {str(e)}")
            
            # Start processing in background thread
            threading.Thread(target=process_in_background, daemon=True).start()
            
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
            return

    def reset_api_keys(self):
        """Reset API keys to default values"""
        self.deepseek_api_key.set(self.default_deepseek_api)
        self.llama_api_key.set(self.default_llama_api)

    def auto_arrange_all_columns(self, df):
        """Automatically arrange and clean columns in the DataFrame"""
        try:
            # Create new columns if they don't exist
            required_columns = ['Company Name', 'Address', 'City', 'State', 'ZIP', 'Phone']
            for col in required_columns:
                if col not in df.columns:
                    df[col] = "N/A"

            # Process each row
            for idx, row in df.iterrows():
                # Extract text from hyperlinks if present
                row_data = []
                for val in row.values:
                    if pd.notna(val) and str(val).strip() != '':
                        # Handle hyperlink objects
                        if isinstance(val, str) and val.startswith('=HYPERLINK'):
                            # Extract display text from HYPERLINK formula
                            match = re.search(r'=HYPERLINK\("[^"]+","([^"]+)"\)', val)
                            if match:
                                row_data.append(match.group(1))
                            else:
                                row_data.append(str(val))
                        else:
                            row_data.append(str(val))
                
                # Join all non-empty values
                row_data = ' '.join(row_data)
                
                # Extract components using the improved method
                components = self.extract_city_state_zip(row_data)
                
                # Update the row with extracted values
                df.at[idx, 'Company Name'] = components['company_name']
                df.at[idx, 'Address'] = components['street_address']
                df.at[idx, 'City'] = components['city']
                df.at[idx, 'State'] = components['state']
                df.at[idx, 'ZIP'] = components['zip_code']
                df.at[idx, 'Phone'] = components['phone']

            # Clean up the DataFrame
            df = df[required_columns]  # Reorder columns
            df = df.replace('', 'N/A')  # Replace empty strings with N/A
            
            return df

        except Exception as e:
            print(f"Error in auto_arrange_columns: {str(e)}")
            return df

    def verify_with_web_search(self, df, progress_callback=None):
        """Run verification with optional progress callback for UI updating"""
        if self.verification_running:
            messagebox.showwarning("Warning", "Verification already running!")
            return df  # Return the original dataframe if verification can't be run

        try:
            # Import threading if needed
            import threading
            import time

            # Show verification is starting
            self.console.insert(END, "\n--- Starting Web Verification ---\n")
            self.console.see(END)
            
            # Set up flags and thread-safe result container
            self.stop_verification_flag = False
            self.verification_running = True
            result_df = [df.copy()]  # Use list to hold result for thread
            processed_rows = [0]  # Track processed rows for progress updates
            
            # Create a copy of the dataframe to work on
            verified_df = df.copy()
            
            # Prepare variables for tracking
            total_rows = len(verified_df)
            verified_count = [0]
            
            # Create thread for processing
            def verification_thread():
                try:
                    for index, row in verified_df.iterrows():
                        if self.stop_verification_flag:
                            break
                        
                        # Update progress
                        processed_rows[0] = index + 1
                        if progress_callback:
                            percent_complete = int((index / total_rows) * 100)
                            progress_callback(percent_complete / 100, f"Processing row {index+1} of {total_rows}")
                        else:
                            self._update_progress(index, total_rows)
                        
                        # Actual verification logic
                        try:
                            # Get business data from current row
                            business_name = row['Company Name'] if 'Company Name' in row else ''
                            address = ''
                            
                            # Build address string
                            if 'Address' in row and pd.notna(row['Address']):
                                address = row['Address']
                            if 'City' in row and pd.notna(row['City']):
                                address += f", {row['City']}"
                            if 'State' in row and pd.notna(row['State']):
                                address += f", {row['State']}"
                            if 'ZIP Code' in row and pd.notna(row['ZIP Code']):
                                address += f" {row['ZIP Code']}"
                            
                            # Get phone number
                            phone = row['Phone'] if 'Phone' in row else ''
                            
                            # Skip if no data to verify
                            if not business_name and not address and not phone:
                                self.console.insert(END, f"Skipping row {index+1}: No verifiable data\n")
                                self.console.see(END)
                                continue
                            
                            # Log what we're verifying
                            self.console.insert(END, f"Verifying row {index+1}: {business_name}\n")
                            self.console.see(END)
                            
                            # Call the verification function
                            query = f"{business_name} {address} {phone}"
                            self.console.insert(END, f"  Search query: {query[:50]}...\n")
                            self.console.see(END)
                            
                            results = verify_business_info(business_name, address, phone)
                            
                            # Process verification results
                            if results and results.get('exists'):
                                verified_count[0] += 1
                                # Store details from the first match
                                if results.get('details') and len(results['details']) > 0:
                                    detail = results['details'][0]
                                    title = detail.get('title', '')
                                    snippet = detail.get('text', '')
                                    
                                    # Show what was found
                                    self.console.insert(END, f"  Found match: {title[:40]}...\n")
                                    self.console.see(END)
                                    
                                    # Update the row with verified info
                                    self.update_from_search_result(verified_df, index, title, snippet)
                                
                                # Log the verification result
                                confidence = results.get('confidence_score', 0)
                                self.console.insert(END, f"  ✓ Verified with {confidence:.1f}% confidence\n")
                                self.console.see(END)
                            else:
                                self.console.insert(END, f"  ✗ Could not verify business info\n")
                                self.console.see(END)
                            
                            # Add a small pause to avoid API rate limits and allow GUI updates
                            time.sleep(0.1)
                            
                        except Exception as e:
                            self.console.insert(END, f"  ! Error verifying row {index+1}: {str(e)}\n")
                            self.console.see(END)
                            continue
                    
                    # Show verification summary
                    self.console.insert(END, f"\n=== Web Verification Complete ===\n")
                    self.console.insert(END, f"Processed {total_rows} businesses, verified {verified_count[0]}\n\n")
                    self.console.see(END)
                    
                    # Store the result
                    result_df[0] = verified_df
                    
                finally:
                    self.verification_running = False
            
            # If progress_callback is provided, run in background thread and update via callbacks
            if progress_callback:
                # Start verification in separate thread
                verify_thread = threading.Thread(target=verification_thread)
                verify_thread.daemon = True
                verify_thread.start()
                
                # Monitor progress and update UI
                while verify_thread.is_alive():
                    # Update progress via callback
                    if progress_callback and total_rows > 0:
                        progress = min(processed_rows[0] / total_rows, 1.0)
                        progress_callback(progress, f"Processed {processed_rows[0]}/{total_rows} businesses")
                    
                    # Sleep a bit to prevent UI freezing
                    time.sleep(0.1)
                
                # Return the processed dataframe from thread
                return result_df[0]
            else:
                # If no callback, run directly (old behavior)
                verification_thread()
                return verified_df
            
        except Exception as e:
            self.console.insert(END, f"Verification Error: {str(e)}\n")
            self.console.see(END)
            messagebox.showerror("Verification Error", str(e))
            return df  # Return original on error
            
        finally:
            self.verification_running = False

    def _update_progress(self, current, total):
        """Update progress bar in GUI"""
        self.console.insert(END, f"Processed {current+1}/{total} businesses...\n")
        self.console.see(END)

    def _verification_complete(self):
        """Handle completion"""
        messagebox.showinfo("Complete", "Web verification finished!")
        
    def stop_verification(self):
        """Allow user to stop verification"""
        if self.verification_running:
            self.stop_verification_flag = True

    def verify_with_geocoding(self, df):
        """Verify addresses using OpenStreetMap geocoding"""
        try:
            import requests
            from time import sleep
            
            print("\nStarting Geocoding verification process...")
            verified_count = 0
            no_data_count = 0
            error_count = 0
            total_rows = len(df)
            
            # Create a copy of the dataframe to avoid SettingWithCopyWarning
            verified_df = df.copy()
            
            for idx, row in verified_df.iterrows():
                # Show progress
                print(f"\rVerifying with geocoding: {idx+1}/{total_rows} rows processed...", end="")
                
                if pd.notna(row['Address']) and pd.notna(row['City']) and pd.notna(row['State']):
                    # Create address string
                    address = f"{row['Address']}, {row['City']}, {row['State']}"
                    
                    # Use Nominatim (OpenStreetMap) geocoding
                    url = f"https://nominatim.openstreetmap.org/search?q={quote_plus(address)}&format=json"
                    try:
                        headers = {'User-Agent': 'CitysearchScraper/1.0'}
                        print(f"\nVerifying address: {address}")
                        response = requests.get(url, headers=headers, timeout=15)  # Increased timeout
                        results = response.json()
                        
                        if results:
                            # Get first result
                            result = results[0]
                            print(f"Found geocoding match with confidence: {result.get('importance', 'N/A')}")
                            
                            # Update address components if significantly different
                            self.update_from_geocoding(verified_df, idx, result)
                            verified_count += 1
                        else:
                            print(f"No geocoding results found for: {address}")
                            
                        sleep(1)  # Be nice to the API
                        
                    except Exception as e:
                        print(f"\nGeocoding error for {address}: {str(e)}")
                        error_count += 1
                        continue
                else:
                    no_data_count += 1
                    print(f"\nSkipping row {idx} - missing required address data")
            
            print(f"\n\nGeocoding verification completed:")
            print(f"- Total rows processed: {total_rows}")
            print(f"- Verified addresses: {verified_count}")
            print(f"- Rows skipped (missing data): {no_data_count}")
            print(f"- Errors encountered: {error_count}")
            
            return verified_df
            
        except Exception as e:
            print(f"\nError in geocoding verification: {str(e)}")
            traceback.print_exc()  # Print full traceback
            return df
            
    def standardize_address(self, address):
        """Standardize address format"""
        # Common abbreviations
        abbrev = {
            'street': 'St', 'avenue': 'Ave', 'boulevard': 'Blvd',
            'road': 'Rd', 'drive': 'Dr', 'lane': 'Ln',
            'suite': 'Ste', 'building': 'Bldg', 'apartment': 'Apt',
            'north': 'N', 'south': 'S', 'east': 'E', 'west': 'W',
            'northeast': 'NE', 'northwest': 'NW', 'southeast': 'SE', 'southwest': 'SW'
        }
        
        # Standardize format
        address = address.strip()
        for word, abbr in abbrev.items():
            pattern = f"\\b{word}\\b"
            address = re.sub(pattern, abbr, address, flags=re.IGNORECASE)
        
        # Standardize numbers (e.g., "First" to "1st")
        number_words = {
            'first': '1st', 'second': '2nd', 'third': '3rd', 'fourth': '4th',
            'fifth': '5th', 'sixth': '6th', 'seventh': '7th', 'eighth': '8th',
            'ninth': '9th', 'tenth': '10th'
        }
        
        for word, num in number_words.items():
            pattern = f"\\b{word}\\b"
            address = re.sub(pattern, num, address, flags=re.IGNORECASE)
            
        return address

    def update_from_search_result(self, df, idx, title, snippet):
        """Update record based on web search results"""
        # Extract potential company name from title
        if len(title) > 5 and title.upper() != df.at[idx, 'Company Name'].upper():
            confidence = self.calculate_name_similarity(df.at[idx, 'Company Name'], title)
            if confidence > 0.8:  # High confidence threshold
                df.at[idx, 'Company Name'] = title
        
        # Look for phone number in snippet
        phone_match = re.search(r'(\d{3}[-.]?\d{3}[-.]?\d{4})', snippet)
        if phone_match and pd.isna(df.at[idx, 'Phone']):
            df.at[idx, 'Phone'] = phone_match.group(1)

    def update_from_geocoding(self, df, idx, result):
        """Update record based on geocoding results"""
        updates_made = []
        
        if 'address' in result:
            addr = result['address']
            
            # Update city if different
            if 'city' in addr and pd.notna(df.at[idx, 'City']):
                if addr['city'].upper() != df.at[idx, 'City'].upper():
                    orig_city = df.at[idx, 'City']
                    df.at[idx, 'City'] = addr['city']
                    updates_made.append(f"City: {orig_city} → {addr['city']}")
            
            # Update state if different
            if 'state' in addr and pd.notna(df.at[idx, 'State']):
                state_abbr = self.get_state_abbreviation(addr['state'])
                if state_abbr and state_abbr != df.at[idx, 'State']:
                    orig_state = df.at[idx, 'State']
                    df.at[idx, 'State'] = state_abbr
                    updates_made.append(f"State: {orig_state} → {state_abbr}")
            
            # Update ZIP if different
            if 'postcode' in addr and pd.notna(df.at[idx, 'ZIP Code']):
                if addr['postcode'] != df.at[idx, 'ZIP Code']:
                    orig_zip = df.at[idx, 'ZIP Code']
                    df.at[idx, 'ZIP Code'] = addr['postcode']
                    updates_made.append(f"ZIP: {orig_zip} → {addr['postcode']}")
        
        if updates_made:
            updates_str = ", ".join(updates_made)
            print(f"Updated: {updates_str}")
        else:
            print("No updates needed - address data matches")

    def calculate_name_similarity(self, name1, name2):
        """Calculate similarity between two company names"""
        from difflib import SequenceMatcher
        return SequenceMatcher(None, name1.upper(), name2.upper()).ratio()

    def get_state_abbreviation(self, state_name):
        """Get state abbreviation from full name"""
        state_name = state_name.upper()
        for abbr, name in self.state_mapping.items():
            if name.upper() == state_name:
                return abbr
        return None

    def search_similar_companies(self, name):
        """Search for similar company names in business databases"""
        try:
            # Use OpenCorporates API (free tier)
            url = f"https://api.opencorporates.com/v0.4/companies/search?q={quote_plus(name)}"
            headers = {'Accept': 'application/json'}
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if 'results' in data and data['results']:
                    return data['results'][0]['company']['name']
            
            return None
            
        except Exception:
            return None

    def import_text_file(self, target_entry):
        """Import text from a file into the specified entry widget"""
        file_path = filedialog.askopenfilename(
            title="Select a text file",
            filetypes=(("Text files", "*.txt"), ("All files", "*.*"))
        )
        if file_path:
            try:
                with open(file_path, 'r') as file:
                    content = file.read()
                    target_entry.delete(0, END)
                    target_entry.insert(0, content)
                self.console.insert(END, f"Successfully imported from {file_path}\n")
            except Exception as e:
                self.console.insert(END, f"Error importing file: {str(e)}\n")

    def remove_duplicates(self, file1_path=None, file2_path=None):
        """
        Remove duplicates with options for 1 or 2 files and row/column deletion
        """
        # Create options window
        options_window = Toplevel(self.data_tools_window)
        options_window.title("Duplicate Removal Options")
        options_window.geometry("400x200")
        options_window.transient(self.data_tools_window)
        options_window.grab_set()
        
        # Add file selection options
        file_var = IntVar(value=1)  # 1 for single file, 2 for two files
        ttk.Radiobutton(options_window, text="Process 1 File", variable=file_var, value=1).pack(anchor=W, pady=5)
        ttk.Radiobutton(options_window, text="Compare 2 Files", variable=file_var, value=2).pack(anchor=W, pady=5)
        
        # Add deletion type options
        delete_var = IntVar(value=1)  # 1 for rows, 2 for columns
        ttk.Radiobutton(options_window, text="Delete Entire Rows", variable=delete_var, value=1).pack(anchor=W, pady=5)
        ttk.Radiobutton(options_window, text="Delete Column Data Only", variable=delete_var, value=2).pack(anchor=W, pady=5)
        
        def process_options():
            options_window.destroy()
            
            if file_var.get() == 1:
                self._process_single_file(delete_var.get())
            else:
                self._process_two_files(delete_var.get())
        
        ttk.Button(options_window, text="Continue", command=process_options).pack(pady=10)

    def _process_single_file(self, delete_type):
        """Handle single file duplicate removal with full UI features"""
        file_path = filedialog.askopenfilename(
            title="Select File",
            filetypes=(("Excel files", "*.xlsx;*.xls"), ("All files", "*.*"))
        )
        if not file_path:
            return
            
        try:
            # Get sheet names
            excel_file = pd.ExcelFile(file_path)
            sheets = excel_file.sheet_names
            
            # Create sheet selection window
            sheet_window = Toplevel(self.data_tools_window)
            sheet_window.title("Select Sheets")
            sheet_window.geometry("400x350")
            sheet_window.transient(self.data_tools_window)
            sheet_window.grab_set()
            
            # Add progress bar
            progress = ttk.Progressbar(sheet_window, orient="horizontal", length=300, mode="determinate")
            progress.pack(pady=5)
            
            # Add status label
            status_label = Label(sheet_window, text="Ready to process")
            status_label.pack()
            
            # Create a frame for the buttons
            button_frame = Frame(sheet_window)
            button_frame.pack(pady=5)
            
            # Create scrollable area for checkboxes
            canvas = Canvas(sheet_window)
            scrollbar = Scrollbar(sheet_window, orient="vertical", command=canvas.yview)
            scrollable_frame = Frame(canvas)
            
            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            
            # Add select all/none buttons
            all_var = BooleanVar(value=True)
            
            def toggle_all():
                state = all_var.get()
                for _, var in selected_sheets:
                    var.set(state)
            
            # Create checkboxes for each sheet
            selected_sheets = []
            Label(scrollable_frame, text="Select Sheets:", font=('Arial', 10, 'bold')).pack(anchor=W)
            for sheet in sheets:
                var = BooleanVar(value=True)
                Checkbutton(scrollable_frame, text=sheet, variable=var).pack(anchor=W)
                selected_sheets.append((sheet, var))
            
            def process_sheets():
                # Get selected sheets
                selected = [sheet for sheet, var in selected_sheets if var.get()]
                
                if not selected:
                    messagebox.showwarning("No Sheets Selected", 
                        "Please select at least one sheet!",
                        parent=sheet_window)
                    return
                
                # Update status
                status_label.config(text="Loading sheets...")
                progress['value'] = 25
                sheet_window.update()
                
                try:
                    # Read selected sheets
                    dfs = []
                    for sheet in selected:
                        df = pd.read_excel(file_path, sheet_name=sheet)
                        dfs.append(df)
                    
                    # Combine sheets if multiple
                    if len(dfs) > 1:
                        df = pd.concat(dfs, ignore_index=True)
                    else:
                        df = dfs[0]
                    
                    status_label.config(text="Sheets loaded!")
                    progress['value'] = 50
                    sheet_window.update()
                    
                    sheet_window.destroy()
                    
                    # Show column selection window
                    show_column_selection(df, dfs)
                    
                except Exception as e:
                    messagebox.showerror("Error", f"An error occurred while loading sheets: {str(e)}", 
                                       parent=sheet_window)
                    return
            
            # Add buttons
            select_all_btn = Button(button_frame, text="Select All", 
                                  command=lambda: [all_var.set(True), toggle_all()])
            select_all_btn.pack(side=LEFT, padx=5)
            
            select_none_btn = Button(button_frame, text="Uncheck All", 
                                   command=lambda: [all_var.set(False), toggle_all()])
            select_none_btn.pack(side=LEFT, padx=5)
            
            process_btn = Button(button_frame, text="Process", command=process_sheets)
            process_btn.pack(side=LEFT, padx=5)
            
            def show_column_selection(df, dfs_list):
                # Show column selection window
                col_window = Toplevel(self.data_tools_window)
                col_window.title("Select Columns for Duplicate Check")
                col_window.geometry("400x450")
                col_window.transient(self.data_tools_window)
                col_window.grab_set()
                
                # Add progress bar
                progress = ttk.Progressbar(col_window, orient="horizontal", length=300, mode="determinate")
                progress.pack(pady=5)
                
                # Add status label
                status_label = Label(col_window, text="Ready to process")
                status_label.pack()
                
                # Create a frame for the buttons
                button_frame = Frame(col_window)
                button_frame.pack(pady=5)
                
                # Create scrollable area for checkboxes
                canvas = Canvas(col_window)
                scrollbar = Scrollbar(col_window, orient="vertical", command=canvas.yview)
                scrollable_frame = Frame(canvas)
                
                scrollable_frame.bind(
                    "<Configure>",
                    lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
                )
                
                canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
                canvas.configure(yscrollcommand=scrollbar.set)
                
                canvas.pack(side="left", fill="both", expand=True)
                scrollbar.pack(side="right", fill="y")
                
                # Add select all/none buttons
                all_var = BooleanVar(value=True)
                
                def toggle_all():
                    state = all_var.get()
                    for _, var in selected_cols:
                        var.set(state)
                
                # Create checkboxes for each column
                selected_cols = []
                
                # Add column checkboxes
                Label(scrollable_frame, text="Select Columns:", font=('Arial', 10, 'bold')).pack(anchor=W)
                for col in df.columns:
                    var = BooleanVar(value=True)
                    Checkbutton(scrollable_frame, text=col, variable=var).pack(anchor=W)
                    selected_cols.append((col, var))
                
                def process():
                    # Disable buttons during processing
                    process_btn.config(state=DISABLED)
                    select_all_btn.config(state=DISABLED)
                    select_none_btn.config(state=DISABLED)
                    
                    # Get selected columns
                    selected = [col for col, var in selected_cols if var.get()]
                    
                    if not selected:
                        messagebox.showwarning("No Columns Selected", 
                            "Please select at least one column!",
                            parent=col_window)
                        # Re-enable buttons
                        process_btn.config(state=NORMAL)
                        select_all_btn.config(state=NORMAL)
                        select_none_btn.config(state=NORMAL)
                        return
                    
                    try:
                        # Update status
                        status_label.config(text="Processing...")
                        progress['value'] = 25
                        col_window.update()
                        
                        # Remove duplicates
                        initial_len = len(df)
                        df_clean = df.drop_duplicates(subset=selected)
                        removed_count = initial_len - len(df_clean)
                        
                        # Update progress
                        status_label.config(text="Preparing to save...")
                        progress['value'] = 50
                        col_window.update()
                        
                        # Save the processed file
                        output_file = filedialog.asksaveasfilename(
                            title="Save Processed File",
                            defaultextension=".xlsx",
                            filetypes=(("Excel files", "*.xlsx"), ("All files", "*.*")),
                            parent=col_window
                        )
                        
                        if output_file:
                            # Save with center alignment
                            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                                df_clean.to_excel(writer, index=False)
                                worksheet = writer.sheets['Sheet1']
                                self.apply_center_alignment(worksheet)
                            
                            # Show results
                            result = f"Removed {removed_count} duplicates\n"
                            result += f"Records remaining: {len(df_clean)}\n"
                            result += "Columns checked: " + ", ".join(selected)
                            
                            messagebox.showinfo("Success", result, parent=col_window)
                            col_window.destroy()
                        
                    except Exception as e:
                        messagebox.showerror("Error", f"An error occurred: {str(e)}", parent=col_window)
                        # Re-enable buttons
                        process_btn.config(state=NORMAL)
                        select_all_btn.config(state=NORMAL)
                        select_none_btn.config(state=NORMAL)
                
                # Add buttons
                select_all_btn = Button(button_frame, text="Select All", 
                                      command=lambda: [all_var.set(True), toggle_all()])
                select_all_btn.pack(side=LEFT, padx=5)
                
                select_none_btn = Button(button_frame, text="Uncheck All", 
                                       command=lambda: [all_var.set(False), toggle_all()])
                select_none_btn.pack(side=LEFT, padx=5)
                
                process_btn = Button(button_frame, text="Process", command=process)
                process_btn.pack(side=LEFT, padx=5)
            
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
            return

    def _process_two_files(self, delete_type):
        """Handle two file comparison and duplicate removal"""
        # Ask user to select files
        file1_path = filedialog.askopenfilename(
            title="Select First File (Old Data)",
            filetypes=(("Excel files", "*.xlsx;*.xls"), ("All files", "*.*"))
        )
        if not file1_path:
            return
            
        file2_path = filedialog.askopenfilename(
            title="Select Second File (New Data)", 
            filetypes=(("Excel files", "*.xlsx;*.xls"), ("All files", "*.*"))
        )
        if not file2_path:
            return

        try:
            # Get sheet names and preview columns from both files
            excel1 = pd.ExcelFile(file1_path)
            excel2 = pd.ExcelFile(file2_path)
            file1_sheets = excel1.sheet_names
            file2_sheets = excel2.sheet_names
            
            # Create sheet selection window
            sheet_window = Toplevel(self.data_tools_window)
            sheet_window.title("Select Sheets")
            sheet_window.geometry("400x350")
            sheet_window.transient(self.data_tools_window)
            sheet_window.grab_set()
            
            # Add progress bar
            progress = ttk.Progressbar(sheet_window, orient="horizontal", length=300, mode="determinate")
            progress.pack(pady=5)
            
            # Add status label
            status_label = Label(sheet_window, text="Ready to process")
            status_label.pack()
            
            # Create a frame for the buttons
            button_frame = Frame(sheet_window)
            button_frame.pack(pady=5)
            
            # Add select all/none buttons
            all_var = BooleanVar(value=True)
            
            def toggle_all():
                state = all_var.get()
                for _, var, _ in selected_sheets:
                    var.set(state)
            
            # Add buttons in a single row
            select_all_btn = Button(button_frame, text="Select All", 
                  command=lambda: [all_var.set(True), toggle_all()])
            select_all_btn.pack(side=LEFT, padx=5)
            
            select_none_btn = Button(button_frame, text="Uncheck All", 
                  command=lambda: [all_var.set(False), toggle_all()])
            select_none_btn.pack(side=LEFT, padx=5)
            
            # Create scrollable area for checkboxes
            canvas = Canvas(sheet_window)
            scrollbar = Scrollbar(sheet_window, orient="vertical", command=canvas.yview)
            scrollable_frame = Frame(canvas)
            
            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            
            # Create checkboxes for each sheet
            selected_sheets = []
            for i, sheet in enumerate(file1_sheets):
                var = BooleanVar(value=True)
                Checkbutton(scrollable_frame, text=f"File 1: {sheet}", variable=var).pack(anchor=W)
                selected_sheets.append((sheet, var, 'file1'))
            
            for i, sheet in enumerate(file2_sheets):
                var = BooleanVar(value=True)
                Checkbutton(scrollable_frame, text=f"File 2: {sheet}", variable=var).pack(anchor=W)
                selected_sheets.append((sheet, var, 'file2'))
            
            def process_sheets():
                # Get selected sheets
                file1_selected = [sheet for sheet, var, file in selected_sheets 
                                if var.get() and file == 'file1']
                file2_selected = [sheet for sheet, var, file in selected_sheets 
                                if var.get() and file == 'file2']
                
                if not file1_selected or not file2_selected:
                    messagebox.showwarning("No Sheets Selected", 
                        "Please select at least one sheet from each file!",
                        parent=sheet_window)
                    return
                    
                # Disable buttons during processing
                process_btn.config(state=DISABLED)
                select_all_btn.config(state=DISABLED)
                select_none_btn.config(state=DISABLED)
                
                def background_process():
                    try:
                        # Update status
                        status_label.config(text="Loading column information...")
                        progress['value'] = 10
                        sheet_window.update()
                        
                        # First, just load column names from the first row of each sheet
                        df1_cols = {}
                        df2_cols = {}
                        
                        for sheet in file1_selected:
                            # Read just the header row (nrows=0 means only header)
                            df1_cols[sheet] = pd.read_excel(file1_path, sheet_name=sheet, nrows=0).columns.tolist()
                        
                        for sheet in file2_selected:
                            df2_cols[sheet] = pd.read_excel(file2_path, sheet_name=sheet, nrows=0).columns.tolist()
                        
                        status_label.config(text="Columns loaded!")
                        progress['value'] = 30
                        sheet_window.update()
                        
                        sheet_window.destroy()
                        
                        # Continue with column selection, passing only column information first
                        self._process_columns(df1_cols, df2_cols, delete_type, file1_path, file2_path, 
                                           file1_selected, file2_selected)
                        
                    except Exception as e:
                        messagebox.showerror("Error", f"An error occurred: {str(e)}",
                                           parent=sheet_window)
                    finally:
                        # Re-enable buttons
                        process_btn.config(state=NORMAL)
                        select_all_btn.config(state=NORMAL)
                        select_none_btn.config(state=NORMAL)
                        status_label.config(text="Ready to process")
                        progress['value'] = 0
                        sheet_window.update()
                
                # Start the background process
                threading.Thread(target=background_process, daemon=True).start()
            
            # Add process button
            process_btn = Button(button_frame, text="Process", 
                  command=process_sheets)
            process_btn.pack(side=LEFT, padx=5)
            
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {str(e)}")

    def _process_columns(self, df1_cols, df2_cols, delete_type=1, file1_path=None, file2_path=None, 
                        file1_sheets=None, file2_sheets=None):
        """Handle column selection and processing"""
        # Show column selection window
        col_window = Toplevel(self.data_tools_window)
        col_window.title("Select Columns for Duplicate Check")
        col_window.geometry("400x450")
        col_window.transient(self.data_tools_window)
        col_window.grab_set()
        
        # Add progress bar
        progress = ttk.Progressbar(col_window, orient="horizontal", length=300, mode="determinate")
        progress.pack(pady=5)
        
        # Add status label
        status_label = Label(col_window, text="Ready to process")
        status_label.pack()
        
        # Create a frame for the buttons
        button_frame = Frame(col_window)
        button_frame.pack(pady=5)
        
        # Add select all/none buttons
        all_var = BooleanVar(value=True)
        
        def toggle_all():
            state = all_var.get()
            for _, var, _ in selected_cols:
                var.set(state)
        
        # Create scrollable area for checkboxes
        canvas = Canvas(col_window)
        scrollbar = Scrollbar(col_window, orient="vertical", command=canvas.yview)
        scrollable_frame = Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Create checkboxes for each column
        selected_cols = []
        
        # File 1 columns
        Label(scrollable_frame, text="File 1 Columns:", font=('Arial', 10, 'bold')).pack(anchor=W)
        # Show columns from first sheet as reference
        first_sheet_cols = df1_cols[file1_sheets[0]]
        for col in first_sheet_cols:
            var = BooleanVar(value=True)
            Checkbutton(scrollable_frame, text=col, variable=var).pack(anchor=W)
            selected_cols.append((col, var, 'file1'))
        
        # File 2 columns
        Label(scrollable_frame, text="File 2 Columns:", font=('Arial', 10, 'bold')).pack(anchor=W, pady=(10, 0))
        first_sheet_cols = df2_cols[file2_sheets[0]]
        for col in first_sheet_cols:
            var = BooleanVar(value=True)
            Checkbutton(scrollable_frame, text=col, variable=var).pack(anchor=W)
            selected_cols.append((col, var, 'file2'))
        
        def process():
            # Disable buttons during processing
            process_btn.config(state=DISABLED)
            select_all_btn.config(state=DISABLED)
            select_none_btn.config(state=DISABLED)
            
            # Get selected columns for both files
            file1_cols_selected = [col for col, var, file in selected_cols if var.get() and file == 'file1']
            file2_cols_selected = [col for col, var, file in selected_cols if var.get() and file == 'file2']
            
            # Check if at least one column is selected from each file
            if not file1_cols_selected or not file2_cols_selected:
                messagebox.showwarning("No Columns Selected", 
                    "Please select at least one column from each file!",
                    parent=col_window)
                return
                
            # Start processing in a background thread
            def background_process():
                try:
                    # Update status
                    status_label.config(text="Loading selected columns...")
                    progress['value'] = 10
                    col_window.update()
                    
                    # Only load the selected columns from each sheet
                    df1_data = []
                    df2_data = []
                    
                    # Load selected columns from file 1
                    for sheet in file1_sheets:
                        df = pd.read_excel(file1_path, sheet_name=sheet, usecols=file1_cols_selected)
                        df1_data.append(df)
                    
                    # Load selected columns from file 2
                    for sheet in file2_sheets:
                        df = pd.read_excel(file2_path, sheet_name=sheet, usecols=file2_cols_selected)
                        df2_data.append(df)
                    
                    # Combine sheets if multiple
                    df1 = pd.concat(df1_data) if len(df1_data) > 1 else df1_data[0]
                    df2 = pd.concat(df2_data) if len(df2_data) > 1 else df2_data[0]
                    
                    # Use pandas for duplicate checking
                    status_label.config(text="Finding duplicates...")
                    progress['value'] = 30
                    col_window.update()
                    
                    # Create combined keys more efficiently
                    df1_key = df1[file1_cols_selected].fillna('').astype(str).agg('|'.join, axis=1)
                    df2_key = df2[file2_cols_selected].fillna('').astype(str).agg('|'.join, axis=1)
                    
                    # Find duplicates
                    duplicate_mask = df2_key.isin(df1_key)
                    
                    # Now load the full data for file 2 sheets that need modification
                    status_label.config(text="Loading full data for processing...")
                    progress['value'] = 50
                    col_window.update()
                    
                    # Read all sheets from file 2 at once
                    all_sheets = pd.read_excel(file2_path, sheet_name=None)
                    
                    # Process based on delete type
                    if delete_type == 1:  # Delete entire rows
                        status_label.config(text="Removing duplicate rows...")
                        progress['value'] = 60
                        col_window.update()
                        
                        # Create a mapping of duplicates to remove
                        dup_dict = dict(zip(df2[file2_cols_selected].fillna('').astype(str).apply(lambda x: '|'.join(x), axis=1), duplicate_mask))
                        
                        # Process each selected sheet
                        for sheet in file2_sheets:
                            if sheet in all_sheets:
                                sheet_df = all_sheets[sheet]
                                # Create key for current sheet
                                sheet_key = sheet_df[file2_cols_selected].fillna('').astype(str).apply(lambda x: '|'.join(x), axis=1)
                                # Mark rows to keep
                                keep_mask = ~sheet_key.map(dup_dict.get).fillna(False)
                                all_sheets[sheet] = sheet_df[keep_mask]
                    
                    else:  # Delete column data only
                        status_label.config(text="Clearing duplicate data in selected columns...")
                        progress['value'] = 60
                        col_window.update()
                        
                        # Create a mapping of duplicates to clear
                        dup_dict = dict(zip(df2[file2_cols_selected].fillna('').astype(str).apply(lambda x: '|'.join(x), axis=1), duplicate_mask))
                        
                        # Process each selected sheet
                        for sheet in file2_sheets:
                            if sheet in all_sheets:
                                sheet_df = all_sheets[sheet]
                                # Create key for current sheet
                                sheet_key = sheet_df[file2_cols_selected].fillna('').astype(str).apply(lambda x: '|'.join(x), axis=1)
                                # Get mask for current sheet
                                clear_mask = sheet_key.map(dup_dict.get).fillna(False)
                                # Clear selected columns where duplicates found
                                sheet_df.loc[clear_mask, file2_cols_selected] = None
                                all_sheets[sheet] = sheet_df
                    
                    # Save the processed file
                    status_label.config(text="Preparing to save...")
                    progress['value'] = 70
                    col_window.update()
                    
                    output_file = filedialog.asksaveasfilename(
                        title="Save Processed File",
                        defaultextension=".xlsx",
                        filetypes=(("Excel files", "*.xlsx"), ("All files", "*.*")),
                        parent=col_window
                    )
                    
                    if output_file:
                        try:
                            status_label.config(text="Saving file...")
                            progress['value'] = 80
                            col_window.update()
                            
                            # Save all sheets to the new file
                            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                                for sheet_name, sheet_df in all_sheets.items():
                                    sheet_df.to_excel(writer, sheet_name=sheet_name, index=False)
                                    worksheet = writer.sheets[sheet_name]
                                    self.apply_center_alignment(worksheet)
                                
                                # Apply formatting
                                status_label.config(text="Applying formatting...")
                                progress['value'] = 90
                                col_window.update()
                                
                                # Bulk apply formatting
                                for sheet_name in writer.sheets:
                                    worksheet = writer.sheets[sheet_name]
                                    # Set column alignment in bulk
                                    for col in worksheet.columns:
                                        worksheet.column_dimensions[col[0].column_letter].alignment = openpyxl.styles.Alignment(horizontal='center')
                                        # Also set alignment for all cells in the column
                                        for cell in col:
                                            cell.alignment = openpyxl.styles.Alignment(horizontal='center')
                            
                            # Final progress update
                            status_label.config(text="Processing complete!")
                            progress['value'] = 100
                            col_window.update()
                            
                            result = f"Found {sum(duplicate_mask)} duplicates\n"
                            result += f"Records processed: {len(df2)} records\n"
                            result += "Columns checked: " + ", ".join(file2_cols_selected)
                            
                            messagebox.showinfo("Success", result, parent=col_window)
                            col_window.destroy()
                            
                        except Exception as e:
                            messagebox.showerror("Save Error", f"Error saving file: {str(e)}", parent=col_window)
                            status_label.config(text="Save failed!")
                            progress['value'] = 0
                            col_window.update()
                            return
                    else:
                        # User cancelled save
                        status_label.config(text="Save cancelled")
                        progress['value'] = 0
                        col_window.update()
                
                except Exception as e:
                    messagebox.showerror("Error", f"An error occurred: {str(e)}", parent=col_window)
                    status_label.config(text="Processing failed!")
                    progress['value'] = 0
                    col_window.update()
                finally:
                    # Re-enable buttons
                    process_btn.config(state=NORMAL)
                    select_all_btn.config(state=NORMAL)
                    select_none_btn.config(state=NORMAL)
            
            # Start the background process
            threading.Thread(target=background_process, daemon=True).start()
        
        select_all_btn = Button(button_frame, text="Select All", 
                              command=lambda: [all_var.set(True), toggle_all()])
        select_all_btn.pack(side=LEFT, padx=5)
        
        select_none_btn = Button(button_frame, text="Uncheck All", 
                               command=lambda: [all_var.set(False), toggle_all()])
        select_none_btn.pack(side=LEFT, padx=5)
        
        process_btn = Button(button_frame, text="Process", 
                            command=process)
        process_btn.pack(side=LEFT, padx=5)

    def check_and_process_files(self):
        """Check if any feature is enabled before processing files"""
        if not any([
            self.merge_var.get(),
            self.remove_duplicates_var.get(),
            self.remove_no_keyword_var.get(),
            self.remove_match_keyword_var.get(),
            self.remove_symbols_var.get(),
            self.auto_arrange_columns_var.get(),
            self.remove_data_var.get(),
            self.remove_blank_rows_var.get(),
            self.auto_arrange_all_columns_var.get(),
            self.separate_by_timezone_var.get()
        ]):
            messagebox.showwarning("No Features Selected", 
                "Please enable at least one feature checkbox first!",
                parent=self.data_tools_window)  # Add parent parameter
            return
        
        # If Remove Duplicates is selected, call remove_duplicates()
        if self.remove_duplicates_var.get():
            self.remove_duplicates()
        else:
            # Otherwise, use the standard process_files flow for other features
            self.process_files()

    def process_blank_rows(self, df):
        """Process blank rows removal with column selection"""
        # Create column selection window
        col_window = Toplevel(self.data_tools_window)
        col_window.title("Select Columns to Check for Blank Values")
        col_window.geometry("400x450")
        col_window.transient(self.data_tools_window)
        col_window.grab_set()
        
        # Add progress bar
        progress = ttk.Progressbar(col_window, orient="horizontal", length=300, mode="determinate")
        progress.pack(pady=5)
        
        # Add status label
        status_label = Label(col_window, text="Select columns to check for blank values")
        status_label.pack()
        
        # Create a frame for the buttons
        button_frame = Frame(col_window)
        button_frame.pack(pady=5)
        
        # Add select all/none buttons
        all_var = BooleanVar(value=True)
        
        def toggle_all():
            state = all_var.get()
            for var in column_vars.values():
                var.set(state)
        
        # Create scrollable area for checkboxes
        canvas = Canvas(col_window)
        scrollbar = Scrollbar(col_window, orient="vertical", command=canvas.yview)
        scrollable_frame = Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Create checkboxes for each column
        column_vars = {}
        Label(scrollable_frame, text="Select Columns:", font=('Arial', 10, 'bold')).pack(anchor=W)
        for col in df.columns:
            var = BooleanVar(value=True)
            Checkbutton(scrollable_frame, text=col, variable=var).pack(anchor=W)
            column_vars[col] = var
        
        # Variable to store the processed DataFrame
        processed_df = [None]
        
        def process():
            # Disable buttons during processing
            process_btn.config(state=DISABLED)
            select_all_btn.config(state=DISABLED)
            select_none_btn.config(state=DISABLED)
            
            # Get selected columns
            selected_columns = [col for col, var in column_vars.items() if var.get()]
            
            if not selected_columns:
                messagebox.showwarning("No Columns Selected", 
                    "Please select at least one column to check for blank values!",
                    parent=col_window)
                # Re-enable buttons
                process_btn.config(state=NORMAL)
                select_all_btn.config(state=NORMAL)
                select_none_btn.config(state=NORMAL)
                return
            
            try:
                # Update status
                status_label.config(text="Processing...")
                progress['value'] = 25
                col_window.update()
                
                # Remove rows where all selected columns are blank
                initial_len = len(df)
                mask = df[selected_columns].notna().any(axis=1)
                df_clean = df[mask]
                removed_count = initial_len - len(df_clean)
                
                # Show results
                result = f"Removed {removed_count} rows with blank values\n"
                result += f"Records remaining: {len(df_clean)}\n"
                result += "Columns checked: " + ", ".join(selected_columns)
                
                messagebox.showinfo("Success", result, parent=col_window)
                processed_df[0] = df_clean
                col_window.destroy()
                
            except Exception as e:
                messagebox.showerror("Error", f"An error occurred: {str(e)}", parent=col_window)
                # Re-enable buttons
                process_btn.config(state=NORMAL)
                select_all_btn.config(state=NORMAL)
                select_none_btn.config(state=NORMAL)
                processed_df[0] = df
        
        # Add buttons
        select_all_btn = Button(button_frame, text="Select All", 
                              command=lambda: [all_var.set(True), toggle_all()])
        select_all_btn.pack(side=LEFT, padx=5)
        
        select_none_btn = Button(button_frame, text="Uncheck All", 
                               command=lambda: [all_var.set(False), toggle_all()])
        select_none_btn.pack(side=LEFT, padx=5)
        
        process_btn = Button(button_frame, text="Process", command=process)
        process_btn.pack(side=LEFT, padx=5)
        
        # Wait for window to close
        col_window.wait_window()
        return processed_df[0]

    def process_files_with_column_order(self, selected_sheets):
        """Process files with the selected column order (added from AmeeraTelScraper1.py)"""
        try:
            # Create progress bar window
            progress_window = Toplevel(self.data_tools_window)
            progress_window.title("Processing Files")
            progress_window.geometry("400x200")
            progress_window.transient(self.data_tools_window)
            progress_window.grab_set()
            
            # Add progress label
            progress_label = ttk.Label(progress_window, text="Processing files...", font=('Arial', 10))
            progress_label.pack(pady=10)
            
            # Add progress bar with determinate mode for better feedback
            progress_bar = ttk.Progressbar(progress_window, mode='determinate', length=350)
            progress_bar.pack(fill=X, padx=20, pady=10)
            
            # Add status label to show detailed status
            status_label = ttk.Label(progress_window, text="Starting process...", font=('Arial', 9))
            status_label.pack(pady=5)
            
            def process():
                try:
                    # Update initial status
                    status_label.config(text="Reading selected sheets...")
                    progress_bar['value'] = 10
                    progress_window.update()
                    
                    # Read and combine all selected sheets
                    dfs = []
                    total_sheets = sum(len(sheets) for sheets in selected_sheets.values())
                    sheets_processed = 0
                    
                    for file_path, sheets in selected_sheets.items():
                        for sheet in sheets:
                            try:
                                # Update status for each sheet
                                file_name = os.path.basename(file_path)
                                status_label.config(text=f"Reading sheet '{sheet}' from {file_name}...")
                                progress_window.update()
                                
                                df = pd.read_excel(file_path, sheet_name=sheet)
                                dfs.append(df)
                                
                                # Update progress based on sheets processed
                                sheets_processed += 1
                                progress_percentage = 10 + (30 * sheets_processed / total_sheets)
                                progress_bar['value'] = progress_percentage
                                progress_window.update()
                                
                            except Exception as e:
                                messagebox.showwarning("Warning", 
                                    f"Error reading sheet '{sheet}' from {os.path.basename(file_path)}: {str(e)}")
                                continue
                    
                    if not dfs:
                        messagebox.showerror("Error", "No data found in selected sheets!")
                        progress_window.destroy()
                        return
                    
                    # Update status for combining data
                    status_label.config(text="Combining data from multiple sheets...")
                    progress_bar['value'] = 50
                    progress_window.update()
                    
                    # Combine all dataframes
                    combined_df = pd.concat(dfs, ignore_index=True)
                    
                    # Update status for applying column order
                    status_label.config(text="Applying custom column order...")
                    progress_bar['value'] = 70
                    progress_window.update()
                    
                    # Apply column ordering using custom order
                    available_columns = set(combined_df.columns)
                    ordered_columns = [col for col in self.column_order if col in available_columns]
                    remaining_columns = list(available_columns - set(ordered_columns))
                    final_column_order = ordered_columns + remaining_columns
                    combined_df = combined_df[final_column_order]
                    
                    # Update status for saving file
                    status_label.config(text="Preparing to save file...")
                    progress_bar['value'] = 80
                    progress_window.update()
                    
                    # Ask user for save location
                    save_path = filedialog.asksaveasfilename(
                        defaultextension=".xlsx",
                        filetypes=[("Excel files", "*.xlsx"), ("All files", "*.*")],
                        title="Save Processed File As"
                    )
                    
                    if save_path:
                        # Update status for saving
                        status_label.config(text=f"Saving file to {os.path.basename(save_path)}...")
                        progress_bar['value'] = 90
                        progress_window.update()
                        
                        # Save the processed file
                        with pd.ExcelWriter(save_path, engine='openpyxl') as writer:
                            combined_df.to_excel(writer, index=False)
                            worksheet = writer.sheets['Sheet1']
                            
                            # Update status for formatting
                            status_label.config(text="Applying center alignment...")
                            progress_window.update()
                            
                            self.apply_center_alignment(worksheet)
                        
                        # Complete the process
                        progress_bar['value'] = 100
                        status_label.config(text="Process completed successfully!")
                        progress_window.update()
                        
                        messagebox.showinfo("Success", f"Files processed and saved successfully to {os.path.basename(save_path)}!")
                    else:
                        # User cancelled save
                        status_label.config(text="Save operation cancelled.")
                    
                    progress_window.destroy()
                    
                except Exception as e:
                    messagebox.showerror("Error", f"An error occurred while processing: {str(e)}")
                    progress_window.destroy()

            # Start processing in a background thread
            threading.Thread(target=process, daemon=True).start()

        except Exception as e:
            messagebox.showerror("Error", f"Initialization error: {str(e)}")

    def remove_blank_rows(self, file_path=None):
        """Remove blank rows with sheet selection first, then column selection"""
        # Ask user to select file if not provided
        if file_path is None:
            file_path = filedialog.askopenfilename(
                title="Select Excel File",
                filetypes=(("Excel files", "*.xlsx;*.xls"), ("All files", "*.*"))
            )
        
        if not file_path:
            return
            
        try:
            # Get sheet names
            excel_file = pd.ExcelFile(file_path)
            sheets = excel_file.sheet_names
            
            # Create sheet selection window
            sheet_window = Toplevel(self.data_tools_window)
            sheet_window.title("Select Sheets")
            sheet_window.geometry("400x350")
            sheet_window.transient(self.data_tools_window)
            sheet_window.grab_set()
            
            # Add progress bar
            progress = ttk.Progressbar(sheet_window, orient="horizontal", length=300, mode="determinate")
            progress.pack(pady=5)
            
            # Add status label
            status_label = Label(sheet_window, text="Select sheets to process")
            status_label.pack()
            
            # Create a frame for the buttons
            button_frame = Frame(sheet_window)
            button_frame.pack(pady=5)
            
            # Create scrollable area for checkboxes
            canvas = Canvas(sheet_window)
            scrollbar = Scrollbar(sheet_window, orient="vertical", command=canvas.yview)
            scrollable_frame = Frame(canvas)
            
            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            
            # Add select all/none buttons
            all_var = BooleanVar(value=True)
            
            def toggle_all():
                state = all_var.get()
                for var in sheet_vars.values():
                    var.set(state)
            
            # Dictionary to store sheet variables
            sheet_vars = {}
            
            # Create checkboxes for each sheet
            selected_sheets = []
            Label(scrollable_frame, text="Select Sheets:", font=('Arial', 10, 'bold')).pack(anchor=W)
            for sheet in sheets:
                var = BooleanVar(value=True)
                Checkbutton(scrollable_frame, text=sheet, variable=var).pack(anchor=W)
                selected_sheets.append((sheet, var))
                sheet_vars[sheet] = var
                
            def process_sheets():
                # Get selected sheets
                selected = [sheet for sheet, var in selected_sheets if var.get()]
                
                if not selected:
                    messagebox.showwarning("No Sheets Selected", 
                        "Please select at least one sheet!",
                        parent=sheet_window)
                    return
                
                # Update status
                status_label.config(text="Loading sheets...")
                progress['value'] = 25
                sheet_window.update()
                
                try:
                    # Read selected sheets
                    dfs = []
                    for sheet in selected:
                        df = pd.read_excel(file_path, sheet_name=sheet)
                        dfs.append((sheet, df))
                    
                    status_label.config(text="Sheets loaded!")
                    progress['value'] = 50
                    sheet_window.update()
                    
                    sheet_window.destroy()
                    
                    # Show column selection window
                    show_column_selection(dfs)
                    
                except Exception as e:
                    messagebox.showerror("Error", f"An error occurred while loading sheets: {str(e)}", 
                                       parent=sheet_window)
                    return
            
            # Add buttons
            select_all_btn = Button(button_frame, text="Select All", 
                                  command=lambda: [all_var.set(True), toggle_all()])
            select_all_btn.pack(side=LEFT, padx=5)
            
            select_none_btn = Button(button_frame, text="Uncheck All", 
                                   command=lambda: [all_var.set(False), toggle_all()])
            select_none_btn.pack(side=LEFT, padx=5)
            
            process_btn = Button(button_frame, text="Process", command=process_sheets)
            process_btn.pack(side=LEFT, padx=5)
            
            def show_column_selection(dfs_list):
                # Get first dataframe to show columns
                df = dfs_list[0][1] if dfs_list else None
                if df is None:
                    messagebox.showerror("Error", "No data found in selected sheets!")
                    return
                
                # Show column selection window
                col_window = Toplevel(self.data_tools_window)
                col_window.title("Select Columns to Check for Blank Values")
                col_window.geometry("400x450")
                col_window.transient(self.data_tools_window)
                col_window.grab_set()
                
                # Add progress bar
                progress = ttk.Progressbar(col_window, orient="horizontal", length=300, mode="determinate")
                progress.pack(pady=5)
                
                # Add status label
                status_label = Label(col_window, text="Select columns to check for blank values")
                status_label.pack()
                
                # Create a frame for the buttons
                button_frame = Frame(col_window)
                button_frame.pack(pady=5)
                
                # Create scrollable area for checkboxes
                canvas = Canvas(col_window)
                scrollbar = Scrollbar(col_window, orient="vertical", command=canvas.yview)
                scrollable_frame = Frame(canvas)
                
                scrollable_frame.bind(
                    "<Configure>",
                    lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
                )
                
                canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
                canvas.configure(yscrollcommand=scrollbar.set)
                
                canvas.pack(side="left", fill="both", expand=True)
                scrollbar.pack(side="right", fill="y")
                
                # Add select all/none buttons
                all_var = BooleanVar(value=True)
                
                def toggle_all():
                    state = all_var.get()
                    for _, var in selected_cols:
                        var.set(state)
                
                # Create checkboxes for each column
                selected_cols = []
                
                # Add column checkboxes
                Label(scrollable_frame, text="Select Columns:", font=('Arial', 10, 'bold')).pack(anchor=W)
                for col in df.columns:
                    var = BooleanVar(value=True)
                    Checkbutton(scrollable_frame, text=col, variable=var).pack(anchor=W)
                    selected_cols.append((col, var))
                
                def process_columns():
                    # Disable buttons during processing
                    process_btn.config(state=DISABLED)
                    select_all_btn.config(state=DISABLED)
                    select_none_btn.config(state=DISABLED)
                    
                    # Get selected columns
                    selected = [col for col, var in selected_cols if var.get()]
                    
                    if not selected:
                        messagebox.showwarning("No Columns Selected", 
                            "Please select at least one column!",
                            parent=col_window)
                        # Re-enable buttons
                        process_btn.config(state=NORMAL)
                        select_all_btn.config(state=NORMAL)
                        select_none_btn.config(state=NORMAL)
                        return
                    
                    try:
                        # Update status
                        status_label.config(text="Processing...")
                        progress['value'] = 25
                        col_window.update()
                        
                        # Process each dataframe
                        processed_dfs = []
                        total_removed = 0
                        
                        for sheet_name, df in dfs_list:
                            # Create a copy of the dataframe
                            df_copy = df.copy()
                            
                            # Remove rows where all selected columns are blank
                            initial_len = len(df_copy)
                            mask = df_copy[selected].notna().any(axis=1)
                            df_filtered = df_copy[mask]
                            removed_count = initial_len - len(df_filtered)
                            total_removed += removed_count
                            
                            processed_dfs.append((sheet_name, df_filtered))
                        
                        # Update progress
                        status_label.config(text="Preparing to save...")
                        progress['value'] = 75
                        col_window.update()
                        
                        # Save the processed file
                        output_file = filedialog.asksaveasfilename(
                            title="Save Processed File",
                            defaultextension=".xlsx",
                            filetypes=(("Excel files", "*.xlsx"), ("All files", "*.*")),
                            parent=col_window
                        )
                        
                        if output_file:
                            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                                for sheet_name, df in processed_dfs:
                                    df.to_excel(writer, sheet_name=sheet_name, index=False)
                                    worksheet = writer.sheets[sheet_name]
                                    self.apply_center_alignment(worksheet)
                            
                            # Show results
                            result = f"Removed {total_removed} rows with blank values\n"
                            result += f"Processed {len(processed_dfs)} sheets\n"
                            result += f"Columns checked: {', '.join(selected)}"
                            
                            messagebox.showinfo("Success", result, parent=col_window)
                            col_window.destroy()
                        
                    except Exception as e:
                        messagebox.showerror("Error", f"An error occurred: {str(e)}", parent=col_window)
                        status_label.config(text="Error occurred")
                        progress['value'] = 0
                        # Re-enable buttons
                        process_btn.config(state=NORMAL)
                        select_all_btn.config(state=NORMAL)
                        select_none_btn.config(state=NORMAL)
                        return
                
                # Add buttons
                select_all_btn = Button(button_frame, text="Select All", 
                                      command=lambda: [all_var.set(True), toggle_all()])
                select_all_btn.pack(side=LEFT, padx=5)
                
                select_none_btn = Button(button_frame, text="Uncheck All", 
                                       command=lambda: [all_var.set(False), toggle_all()])
                select_none_btn.pack(side=LEFT, padx=5)
                
                process_btn = Button(button_frame, text="Process", command=process_columns)
                process_btn.pack(side=LEFT, padx=5)
                
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
            return

    def remove_data(self, file_path=None):
        """Remove data based on keywords with option for with/without matching"""
        # Ask user to select file if not provided
        if file_path is None:
            file_path = filedialog.askopenfilename(
                title="Select Excel File",
                filetypes=(("Excel files", "*.xlsx;*.xls"), ("All files", "*.*"))
            )
        
        if not file_path:
            return
            
        try:
            # First, ask user which type of removal to perform
            option_window = Toplevel(self.data_tools_window)
            option_window.title("Select Removal Type")
            option_window.geometry("600x300")  # Increased height to accommodate new options
            option_window.transient(self.data_tools_window)
            option_window.grab_set()
            
            # Create variable to store option
            removal_type = IntVar(value=1)  # Default: remove data without keywords
            
            # Add label for offline options
            Label(option_window, text="Offline Mode (Local Processing):", 
                 font=('Arial', 10, 'bold')).pack(pady=(10,5), padx=10, anchor=W)
            
            # Add options - offline mode (original options)
            Radiobutton(option_window, text="Remove data WITHOUT keywords (keep rows that have keywords)", 
                       variable=removal_type, value=1).pack(anchor=W, padx=20, pady=3)
            Radiobutton(option_window, text="Remove data MATCHING keywords (remove rows that have keywords)", 
                       variable=removal_type, value=2).pack(anchor=W, padx=20, pady=3)
            
            # Add label for online options
            Label(option_window, text="Online Mode (Web Verification):", 
                 font=('Arial', 10, 'bold')).pack(pady=(15,5), padx=10, anchor=W)
                 
            # Add options - online mode (new options)
            Radiobutton(option_window, text="Remove data WITHOUT keywords using web verification (keep rows that have keywords)", 
                       variable=removal_type, value=3).pack(anchor=W, padx=20, pady=3)
            Radiobutton(option_window, text="Remove data MATCHING keywords using web verification (remove rows that have keywords)", 
                       variable=removal_type, value=4).pack(anchor=W, padx=20, pady=3)
            
            # Store reference to continue the process
            continue_process = [False]
            
            def on_next():
                continue_process[0] = True
                option_window.destroy()
            
            Button(option_window, text="Next", command=on_next).pack(pady=20)
            
            # Wait for window to close
            option_window.wait_window()
            
            # Check if user clicked Next
            if not continue_process[0]:
                return
            
            # Get sheet names
            excel_file = pd.ExcelFile(file_path)
            sheets = excel_file.sheet_names
            
            # Create sheet selection window
            sheet_window = Toplevel(self.data_tools_window)
            sheet_window.title("Select Sheets")
            sheet_window.geometry("400x350")
            sheet_window.transient(self.data_tools_window)
            sheet_window.grab_set()
            
            # Add progress bar
            progress = ttk.Progressbar(sheet_window, orient="horizontal", length=300, mode="determinate")
            progress.pack(pady=5)
            
            # Add status label
            status_label = Label(sheet_window, text="Select sheets to process")
            status_label.pack()
            
            # Create a frame for the buttons
            button_frame = Frame(sheet_window)
            button_frame.pack(pady=5)
            
            # Create scrollable area for checkboxes
            canvas = Canvas(sheet_window)
            scrollbar = Scrollbar(sheet_window, orient="vertical", command=canvas.yview)
            scrollable_frame = Frame(canvas)
            
            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            
            # Add select all/none buttons
            all_var = BooleanVar(value=True)
            
            def toggle_all():
                state = all_var.get()
                for _, var in selected_sheets:
                    var.set(state)
            
            # Create checkboxes for each sheet
            selected_sheets = []
            Label(scrollable_frame, text="Select Sheets:", font=('Arial', 10, 'bold')).pack(anchor=W)
            for sheet in sheets:
                var = BooleanVar(value=True)
                Checkbutton(scrollable_frame, text=sheet, variable=var).pack(anchor=W)
                selected_sheets.append((sheet, var))
                
            def process_sheets():
                # Get selected sheets
                selected = [sheet for sheet, var in selected_sheets if var.get()]
                
                if not selected:
                    messagebox.showwarning("No Sheets Selected", 
                        "Please select at least one sheet!",
                        parent=sheet_window)
                    return
                
                # Update status
                status_label.config(text="Loading sheets...")
                progress['value'] = 25
                sheet_window.update()
                
                try:
                    # Read selected sheets
                    dfs = []
                    for sheet in selected:
                        df = pd.read_excel(file_path, sheet_name=sheet)
                        dfs.append((sheet, df))
                    
                    status_label.config(text="Sheets loaded!")
                    progress['value'] = 50
                    sheet_window.update()
                    
                    sheet_window.destroy()
                    
                    # Show column selection window
                    show_column_selection(dfs)
                    
                except Exception as e:
                    messagebox.showerror("Error", f"An error occurred while loading sheets: {str(e)}", 
                                       parent=sheet_window)
                    return
            
            # Add buttons
            select_all_btn = Button(button_frame, text="Select All", 
                                  command=lambda: [all_var.set(True), toggle_all()])
            select_all_btn.pack(side=LEFT, padx=5)
            
            select_none_btn = Button(button_frame, text="Uncheck All", 
                                   command=lambda: [all_var.set(False), toggle_all()])
            select_none_btn.pack(side=LEFT, padx=5)
            
            process_btn = Button(button_frame, text="Process", command=process_sheets)
            process_btn.pack(side=LEFT, padx=5)
            
            def show_column_selection(dfs_list):
                # Get first dataframe to show columns
                df = dfs_list[0][1] if dfs_list else None
                if df is None:
                    messagebox.showerror("Error", "No data found in selected sheets!")
                    return
                
                # Show column selection window
                col_window = Toplevel(self.data_tools_window)
                col_window.title("Select Columns to Check for Keywords")
                col_window.geometry("400x450")
                col_window.transient(self.data_tools_window)
                col_window.grab_set()
                
                # Add progress bar
                progress = ttk.Progressbar(col_window, orient="horizontal", length=300, mode="determinate")
                progress.pack(pady=5)
                
                # Add status label
                status_label = Label(col_window, text="Select columns to check for keywords")
                status_label.pack()
                
                # Create a frame for the buttons
                button_frame = Frame(col_window)
                button_frame.pack(pady=5)
                
                # Create scrollable area for checkboxes
                canvas = Canvas(col_window)
                scrollbar = Scrollbar(col_window, orient="vertical", command=canvas.yview)
                scrollable_frame = Frame(canvas)
                
                scrollable_frame.bind(
                    "<Configure>",
                    lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
                )
                
                canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
                canvas.configure(yscrollcommand=scrollbar.set)
                
                canvas.pack(side="left", fill="both", expand=True)
                scrollbar.pack(side="right", fill="y")
                
                # Add select all/none buttons
                all_var = BooleanVar(value=True)
                
                def toggle_all():
                    state = all_var.get()
                    for _, var in selected_cols:
                        var.set(state)
                
                # Create checkboxes for each column
                selected_cols = []
                
                # Add column checkboxes
                Label(scrollable_frame, text="Select Columns:", font=('Arial', 10, 'bold')).pack(anchor=W)
                for col in df.columns:
                    var = BooleanVar(value=True)
                    Checkbutton(scrollable_frame, text=col, variable=var).pack(anchor=W)
                    selected_cols.append((col, var))
                
                def process_columns():
                    # Disable buttons during processing
                    process_btn.config(state=DISABLED)
                    select_all_btn.config(state=DISABLED)
                    select_none_btn.config(state=DISABLED)
                    
                    # Get selected columns
                    selected = [col for col, var in selected_cols if var.get()]
                    
                    if not selected:
                        messagebox.showwarning("No Columns Selected", 
                            "Please select at least one column!",
                            parent=col_window)
                        # Re-enable buttons
                        process_btn.config(state=NORMAL)
                        select_all_btn.config(state=NORMAL)
                        select_none_btn.config(state=NORMAL)
                        return
                    
                    # Show keywords input window
                    col_window.destroy()
                    show_keywords_input(dfs_list, selected, removal_type.get())
                
                # Add buttons
                select_all_btn = Button(button_frame, text="Select All", 
                                      command=lambda: [all_var.set(True), toggle_all()])
                select_all_btn.pack(side=LEFT, padx=5)
                
                select_none_btn = Button(button_frame, text="Uncheck All", 
                                       command=lambda: [all_var.set(False), toggle_all()])
                select_none_btn.pack(side=LEFT, padx=5)
                
                process_btn = Button(button_frame, text="Next", command=process_columns)
                process_btn.pack(side=LEFT, padx=5)
                
            def show_keywords_input(dfs_list, selected_columns, removal_option):
                # Show keywords input window
                keywords_window = Toplevel(self.data_tools_window)
                
                # Set window title based on option
                if removal_option == 1 or removal_option == 3:
                    keywords_window.title("Enter Keywords to Keep")
                else:
                    keywords_window.title("Enter Keywords to Remove")
                    
                # Check if this is web verification mode
                is_web_mode = removal_option >= 3
                
                # Adjust window size based on mode
                window_height = 500 if is_web_mode else 400
                keywords_window.geometry(f"450x{window_height}")
                keywords_window.transient(self.data_tools_window)
                keywords_window.grab_set()
                
                # Add instruction label
                if removal_option == 1 or removal_option == 3:
                    Label(keywords_window, text="Enter keywords to keep (comma separated):", 
                         font=('Arial', 10)).pack(pady=10, padx=10, anchor=W)
                    Label(keywords_window, text="Rows WITHOUT these keywords will be removed", 
                         font=('Arial', 9)).pack(pady=0, padx=10, anchor=W)
                else:
                    Label(keywords_window, text="Enter keywords to remove (comma separated):", 
                         font=('Arial', 10)).pack(pady=10, padx=10, anchor=W)
                    Label(keywords_window, text="Rows WITH these keywords will be removed", 
                         font=('Arial', 9)).pack(pady=0, padx=10, anchor=W)
                
                # Add example label
                Label(keywords_window, text="Example: machine, shop, manufacturing, metal", 
                     font=('Arial', 9)).pack(pady=5, padx=10, anchor=W)
                
                # Add text entry for keywords
                keywords_text = scrolledtext.ScrolledText(keywords_window, width=40, height=5)
                keywords_text.pack(pady=10, padx=10, fill=X)
                keywords_text.insert(END, "machine, shop, manufacturing, metal")  # Default keywords
                
                # Web verification section (only for web mode)
                if is_web_mode:
                    # Add separator
                    ttk.Separator(keywords_window, orient='horizontal').pack(fill='x', pady=10)
                    
                    # Add web verification section
                    Label(keywords_window, text="Web Verification Settings:", 
                         font=('Arial', 10, 'bold')).pack(pady=5, padx=10, anchor=W)
                    
                    # Create frame for web settings
                    web_settings_frame = Frame(keywords_window)
                    web_settings_frame.pack(pady=5, padx=10, fill=X)
                    
                    # Add timeout setting
                    Label(web_settings_frame, text="Search timeout (seconds):").grid(row=0, column=0, sticky=W, pady=2)
                    timeout_entry = Entry(web_settings_frame, width=10)
                    timeout_entry.insert(0, "10")
                    timeout_entry.grid(row=0, column=1, sticky=W, pady=2)
                    
                    # Add max results setting
                    Label(web_settings_frame, text="Max search results:").grid(row=1, column=0, sticky=W, pady=2)
                    max_results_entry = Entry(web_settings_frame, width=10)
                    max_results_entry.insert(0, "3")
                    max_results_entry.grid(row=1, column=1, sticky=W, pady=2)
                
                # Add options frame
                options_frame = Frame(keywords_window)
                options_frame.pack(pady=10, padx=10, fill=X)
                
                # Add case-sensitive option
                case_sensitive_var = BooleanVar(value=False)
                Checkbutton(options_frame, text="Case sensitive", variable=case_sensitive_var).pack(anchor=W)
                
                # Add progress bar
                progress = ttk.Progressbar(keywords_window, orient="horizontal", length=300, mode="determinate")
                progress.pack(pady=5)
                
                # Add status label
                status_label = Label(keywords_window, text="Ready to process")
                status_label.pack()
                
                def process_keywords():
                    # Get keywords from text entry
                    keywords_str = keywords_text.get("1.0", END).strip()
                    keywords = [k.strip() for k in keywords_str.split(',') if k.strip()]
                    
                    # Check if at least one keyword is specified
                    if not keywords:
                        messagebox.showwarning("No Keywords Specified", 
                            "Please enter at least one keyword!",
                            parent=keywords_window)
                        return
                    
                    # Reset cancel flag
                    cancel_process[0] = False
                    
                    # Get web verification settings if in web mode
                    timeout = 10
                    max_results = 3
                    
                    if is_web_mode:
                        try:
                            # Get timeout value from the entry field
                            timeout = int(timeout_entry.get())
                            if timeout < 1:
                                timeout = 10
                        except ValueError:
                            timeout = 10
                            
                        try:
                            # Get max results value from the entry field
                            max_results = int(max_results_entry.get())
                            if max_results < 1:
                                max_results = 3
                        except ValueError:
                            max_results = 3
                    
                    # Reset cancel flag
                    cancel_process[0] = False
                    
                    # Update status
                    status_label.config(text="Processing...")
                    progress['value'] = 0
                    keywords_window.update()
                    
                    # Enable cancel button
                    cancel_button.config(state=NORMAL)
                    
                    try:
                        # Process each dataframe
                        processed_dfs = []
                        total_rows = 0
                        total_removed = 0
                        
                        progress_increment = 75 / len(dfs_list)
                        current_progress = 0
                        
                        for sheet_name, df in dfs_list:
                            # Create a copy of the dataframe
                            df_copy = df.copy()
                            total_rows += len(df_copy)
                            
                            # Create a mask for each column and combine them
                            initial_len = len(df_copy)
                            
                            # Initialize the mask based on removal option
                            if removal_option == 1 or removal_option == 3:  # Keep rows with keywords
                                combined_mask = pd.Series(False, index=df_copy.index)  # Start with all False (all removed)
                            else:  # Remove rows with keywords
                                combined_mask = pd.Series(True, index=df_copy.index)  # Start with all True (all kept)
                            
                            # For offline modes (1 and 2)
                            if removal_option == 1 or removal_option == 2:
                                for col in selected_columns:
                                    if col in df_copy.columns:
                                        # Try to convert column to string if it's not already
                                        if not pd.api.types.is_string_dtype(df_copy[col]):
                                            df_copy[col] = df_copy[col].astype(str)
                                        
                                        for keyword in keywords:
                                            if removal_option == 1:  # Remove WITHOUT keywords (keep rows with keywords)
                                                if case_sensitive_var.get():
                                                    keyword_mask = df_copy[col].str.contains(keyword, na=False)
                                                else:
                                                    keyword_mask = df_copy[col].str.contains(keyword, case=False, na=False)
                                                combined_mask = combined_mask | keyword_mask
                                            else:  # Remove MATCHING keywords
                                                if case_sensitive_var.get():
                                                    keyword_mask = ~df_copy[col].str.contains(keyword, na=False)
                                                else:
                                                    keyword_mask = ~df_copy[col].str.contains(keyword, case=False, na=False)
                                                combined_mask = combined_mask & keyword_mask
                            # For web verification modes (3 and 4)
                            else:
                                # Process each row with web verification
                                web_total = len(df_copy)
                                web_current = 0
                                
                                for idx, row in df_copy.iterrows():
                                    # Check if cancel was requested
                                    if cancel_process[0]:
                                        status_label.config(text="Process cancelled")
                                        # Disable cancel button
                                        cancel_button.config(state=DISABLED)
                                        keywords_window.update()
                                        return
                                        
                                    web_current += 1
                                    
                                    # Update progress for web search
                                    web_progress = (web_current / web_total) * progress_increment
                                    progress['value'] = current_progress + web_progress
                                    progress_text = f"Processing web verification: {web_current}/{web_total} rows"
                                    status_label.config(text=progress_text)
                                    keywords_window.update()
                                    
                                    # Extract search text from selected columns
                                    search_texts = []
                                    for col in selected_columns:
                                        if col in df_copy.columns and pd.notna(row[col]):
                                            search_texts.append(str(row[col]))
                                    
                                    if not search_texts:
                                        continue
                                        
                                    search_text = " ".join(search_texts)
                                    
                                    # Perform web verification
                                    matched_keywords = self.web_verify_text(
                                        search_text, 
                                        keywords,
                                        case_sensitive=case_sensitive_var.get(),
                                        timeout=timeout,
                                        max_results=max_results
                                    )
                                    
                                    # Update mask based on matched keywords
                                    if removal_option == 3:  # Keep rows with keywords
                                        if matched_keywords:  # If any keyword matched, keep this row
                                            combined_mask.at[idx] = True
                                    else:  # Remove rows with keywords
                                        if matched_keywords:  # If any keyword matched, remove this row
                                            combined_mask.at[idx] = False
                            
                            # Check if cancel was requested
                            if cancel_process[0]:
                                status_label.config(text="Process cancelled")
                                # Disable cancel button
                                cancel_button.config(state=DISABLED)
                                keywords_window.update()
                                return
                                
                            # Filter based on the combined mask
                            df_filtered = df_copy[combined_mask]
                            removed_count = initial_len - len(df_filtered)
                            total_removed += removed_count
                            
                            processed_dfs.append((sheet_name, df_filtered))
                            
                            # Update progress
                            current_progress += progress_increment
                            progress['value'] = current_progress
                            keywords_window.update()
                        
                        # Update progress
                        status_label.config(text="Preparing to save...")
                        progress['value'] = 75
                        # Disable cancel button
                        cancel_button.config(state=DISABLED)
                        keywords_window.update()
                        
                        # Save the processed file
                        output_file = filedialog.asksaveasfilename(
                            title="Save Processed File",
                            defaultextension=".xlsx",
                            filetypes=(("Excel files", "*.xlsx"), ("All files", "*.*")),
                            parent=keywords_window
                        )
                        
                        if output_file:
                            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                                for sheet_name, df in processed_dfs:
                                    df.to_excel(writer, sheet_name=sheet_name, index=False)
                                    worksheet = writer.sheets[sheet_name]
                                    self.apply_center_alignment(worksheet)
                            
                            # Show results
                            mode_type = ""
                            if removal_option == 1:
                                mode_type = "kept (with keywords)"
                            elif removal_option == 2:
                                mode_type = "removed (with keywords)"
                            elif removal_option == 3:
                                mode_type = "kept (with verified keywords)"
                            else:
                                mode_type = "removed (with verified keywords)"
                                
                            result = f"Removed {total_removed} rows out of {total_rows} total rows\n"
                            result += f"Processed {len(processed_dfs)} sheets\n"
                            result += f"Columns checked: {', '.join(selected_columns)}\n"
                            
                            if is_web_mode:
                                result += f"\nWeb verification mode: {mode_type}\n"
                                result += f"Web search timeout: {timeout} seconds\n"
                                result += f"Max search results: {max_results}\n"
                                
                            messagebox.showinfo("Processing Complete", result, parent=keywords_window)
                            keywords_window.destroy()
                        else:
                            messagebox.showinfo("Processing Cancelled", "No file was saved.", parent=keywords_window)
                            keywords_window.destroy()
                    
                    except Exception as e:
                        messagebox.showerror("Error", f"An error occurred: {str(e)}", parent=keywords_window)
                        print(f"Error in process_keywords: {str(e)}")
                
                # Add process button and cancel button
                button_frame = Frame(keywords_window)
                button_frame.pack(pady=10)
                
                process_btn = Button(button_frame, text="Process", command=process_keywords)
                process_btn.pack(side=LEFT, padx=10)
                
                # Create a cancel button that will be enabled during processing
                cancel_button = Button(button_frame, text="Cancel", state=DISABLED)
                cancel_button.pack(side=LEFT, padx=10)
                
                # Flag to track if process should be cancelled
                cancel_process = [False]
                
                def on_cancel():
                    cancel_process[0] = True
                    cancel_button.config(state=DISABLED)
                    status_label.config(text="Cancelling...")
                
                cancel_button.config(command=on_cancel)
                
                
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
            return

    def web_verify_text(self, search_text, keywords, case_sensitive=False, timeout=10, max_results=3):
        """
        Verify if the keywords are related to the search text by checking web search results.
        Returns a list of matched keywords.
        """
        import requests
        from urllib.parse import quote_plus
        import time
        import re
        
        matched_keywords = []
        
        for keyword in keywords:
            try:
                # Construct search query
                query = f"{search_text} {keyword}"
                encoded_query = quote_plus(query)
                search_url = f"https://www.google.com/search?q={encoded_query}&num={max_results}"
                
                # Add headers to avoid being blocked
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.5',
                    'Referer': 'https://www.google.com/'
                }
                
                # Perform search
                response = requests.get(search_url, headers=headers, timeout=timeout)
                
                # Check if keyword is related to search text
                if response.status_code == 200:
                    keyword_lower = keyword.lower() if not case_sensitive else keyword
                    response_text = response.text if case_sensitive else response.text.lower()
                    
                    # Check if keyword is found in any result snippet
                    # Look for snippets - text between <span class="..." role="text"> and </span>
                    snippet_pattern = r'<span class="[^"]*?" role="text">([^<]+)</span>'
                    snippets = re.findall(snippet_pattern, response.text)
                    
                    is_related = False
                    for snippet in snippets:
                        snippet_text = snippet if case_sensitive else snippet.lower()
                        if keyword_lower in snippet_text:
                            is_related = True
                            break
                    
                    if is_related:
                        matched_keywords.append(keyword)
                
                # Add a small delay to avoid being blocked
                time.sleep(0.5)
                
            except Exception as e:
                print(f"Error searching for {keyword}: {str(e)}")
                continue
        
        return matched_keywords

    def separate_by_timezone(self, file_path=None):
        """
        Separate data by state timezone with sheet selection first, 
        then a window with state checkboxes to select which states to save.
        """
        # Make sure we have state-to-timezone mapping
        if not hasattr(self, 'state_to_timezone'):
            # Define state to timezone mapping
            self.state_to_timezone = {
                # Eastern Time Zone
                'CT': 'Eastern', 'DE': 'Eastern', 'FL': 'Eastern', 'GA': 'Eastern',
                'IN': 'Eastern', 'KY': 'Eastern', 'MA': 'Eastern', 'MD': 'Eastern',
                'ME': 'Eastern', 'MI': 'Eastern', 'NC': 'Eastern', 'NH': 'Eastern',
                'NJ': 'Eastern', 'NY': 'Eastern', 'OH': 'Eastern', 'PA': 'Eastern',
                'RI': 'Eastern', 'SC': 'Eastern', 'TN': 'Eastern', 'VA': 'Eastern',
                'VT': 'Eastern', 'WV': 'Eastern', 'DC': 'Eastern',
                
                # Central Time Zone
                'AL': 'Central', 'AR': 'Central', 'IA': 'Central', 'IL': 'Central',
                'KS': 'Central', 'LA': 'Central', 'MN': 'Central', 'MO': 'Central',
                'MS': 'Central', 'ND': 'Central', 'NE': 'Central', 'OK': 'Central',
                'SD': 'Central', 'TX': 'Central', 'WI': 'Central',
                
                # Mountain Time Zone
                'CO': 'Mountain', 'ID': 'Mountain', 'MT': 'Mountain', 'NM': 'Mountain',
                'UT': 'Mountain', 'WY': 'Mountain', 'AZ': 'Mountain',
                
                # Pacific Time Zone
                'CA': 'Pacific', 'NV': 'Pacific', 'OR': 'Pacific', 'WA': 'Pacific',
                
                # Alaska Time Zone
                'AK': 'Alaska',
                
                # Hawaii-Aleutian Time Zone
                'HI': 'Hawaii'
            }
        
        # Ask user to select file if not provided
        if file_path is None:
            file_path = filedialog.askopenfilename(
                title="Select Excel File",
                filetypes=(("Excel files", "*.xlsx;*.xls"), ("All files", "*.*"))
            )
        
        if not file_path:
            return
            
        try:
            # Get sheet names
            excel_file = pd.ExcelFile(file_path)
            sheets = excel_file.sheet_names
            
            # Create sheet selection window
            sheet_window = Toplevel(self.data_tools_window)
            sheet_window.title("Select Sheets")
            sheet_window.geometry("400x350")
            sheet_window.transient(self.data_tools_window)
            sheet_window.grab_set()
            
            # Add progress bar
            progress = ttk.Progressbar(sheet_window, orient="horizontal", length=300, mode="determinate")
            progress.pack(pady=5)
            
            # Add status label
            status_label = Label(sheet_window, text="Ready to process")
            status_label.pack()
            
            # Create a frame for the buttons
            button_frame = Frame(sheet_window)
            button_frame.pack(pady=5)
            
            # Create scrollable area for checkboxes
            canvas = Canvas(sheet_window)
            scrollbar = Scrollbar(sheet_window, orient="vertical", command=canvas.yview)
            scrollable_frame = Frame(canvas)
            
            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            
            # Add select all/none buttons
            all_var = BooleanVar(value=True)
            
            def toggle_all():
                state = all_var.get()
                for var in sheet_vars.values():
                    var.set(state)
            
            ttk.Checkbutton(button_frame, text="Select All", variable=all_var, 
                           command=toggle_all).pack(side=LEFT, padx=5)
            
            # Create variables for each sheet
            sheet_vars = {}
            for sheet in sheets:
                var = BooleanVar(value=True)
                sheet_vars[sheet] = var
                ttk.Checkbutton(scrollable_frame, text=sheet, variable=var).pack(anchor=W)
            
            # Process button
            def process_sheets():
                # Disable buttons during processing
                process_btn.configure(state='disabled')
                
                # Get selected sheets
                selected_sheets = [sheet for sheet, var in sheet_vars.items() if var.get()]
                
                if not selected_sheets:
                    messagebox.showwarning("Warning", "No sheets selected!")
                    process_btn.configure(state='normal')
                    return
                
                # Update progress and status
                progress['value'] = 10
                status_label.config(text="Reading selected sheets...")
                sheet_window.update()
                
                # Read all selected sheets into dataframes
                dfs_list = []
                
                try:
                    # Create a combined dataframe for all sheets
                    all_df = pd.DataFrame()
                    
                    for sheet in selected_sheets:
                        df = pd.read_excel(file_path, sheet_name=sheet)
                        dfs_list.append((sheet, df))
                        all_df = pd.concat([all_df, df], ignore_index=True)
                    
                    # Close the sheet selection window
                    sheet_window.destroy()
                    
                    # Check if 'State' column exists
                    if 'State' not in all_df.columns:
                        messagebox.showerror("Error", "No 'State' column found in data!")
                        return
                    
                    # Get unique states from data
                    states = all_df['State'].dropna().unique()
                    valid_states = []
                    
                    # Create states by timezone
                    timezones = {}
                    for state in states:
                        if isinstance(state, str) and len(state) == 2 and state in self.state_to_timezone:
                            timezone = self.state_to_timezone[state]
                            if timezone not in timezones:
                                timezones[timezone] = []
                            timezones[timezone].append(state)
                            valid_states.append(state)
                    
                    # If no valid states found
                    if not valid_states:
                        messagebox.showerror("Error", "No valid state codes found in data!")
                        return
                    
                    # Create timezone selection window
                    timezone_window = Toplevel(self.data_tools_window)
                    timezone_window.title("Select States by Timezone")
                    timezone_window.geometry("600x600")
                    timezone_window.transient(self.data_tools_window)
                    timezone_window.grab_set()
                    
                    # Create a notebook with tabs for each timezone
                    notebook = ttk.Notebook(timezone_window)
                    notebook.pack(fill='both', expand=True, padx=10, pady=10)
                    
                    # Create dictionary to store checkbox vars for each state
                    state_vars = {}
                    
                    # Store variables for "Select All" in each timezone
                    timezone_all_vars = {}
                    
                    # Create a tab for each timezone
                    for timezone, states in timezones.items():
                        # Create a frame for this timezone
                        tab = Frame(notebook)
                        notebook.add(tab, text=f"{timezone} Time")
                        
                        # Create a title label
                        Label(tab, text=f"Select states in {timezone} timezone:", 
                             font=('Arial', 11, 'bold')).pack(pady=10, anchor=W)
                        
                        # Create scrollable area for state checkboxes
                        states_canvas = Canvas(tab)
                        states_scrollbar = Scrollbar(tab, orient="vertical", command=states_canvas.yview)
                        states_frame = Frame(states_canvas)
                        
                        states_frame.bind(
                            "<Configure>",
                            lambda e: states_canvas.configure(scrollregion=states_canvas.bbox("all"))
                        )
                        
                        states_canvas.create_window((0, 0), window=states_frame, anchor="nw")
                        states_canvas.configure(yscrollcommand=states_scrollbar.set)
                        
                        # Pack canvas and scrollbar
                        states_canvas.pack(side="left", fill="both", expand=True, padx=5, pady=5)
                        states_scrollbar.pack(side="right", fill="y", pady=5)
                        
                        # Add toggle all button for this timezone
                        timezone_all_vars[timezone] = BooleanVar(value=True)
                        
                        # Create a toggle function for this timezone
                        def make_toggle_func(tz_states, tz):
                            def toggle_func():
                                state = timezone_all_vars[tz].get()
                                for st in tz_states:
                                    state_vars[st].set(state)
                            return toggle_func
                        
                        ttk.Checkbutton(states_frame, text="Select All", 
                                       variable=timezone_all_vars[timezone], 
                                       command=make_toggle_func(states, timezone)).pack(anchor=W, pady=5)
                        
                        # Add checkboxes for each state in this timezone
                        for state in sorted(states):
                            var = BooleanVar(value=True)
                            state_vars[state] = var
                            state_name = self.state_mapping.get(state, state)
                            ttk.Checkbutton(states_frame, text=f"{state} - {state_name}", 
                                           variable=var).pack(anchor=W, padx=15)
                    
                    # Create a frame for the output options
                    options_frame = Frame(timezone_window)
                    options_frame.pack(fill=X, padx=10, pady=10)
                    
                    # Output option radio buttons
                    output_option = IntVar(value=1)
                    
                    Label(options_frame, text="Output Options:", 
                         font=('Arial', 11, 'bold')).pack(anchor=W, pady=(10, 5))
                    
                    ttk.Radiobutton(options_frame, text="Save data separately for each state", 
                                   variable=output_option, value=1).pack(anchor=W, padx=15)
                    ttk.Radiobutton(options_frame, text="Save data by timezone (merge states in same timezone)", 
                                   variable=output_option, value=2).pack(anchor=W, padx=15)
                    ttk.Radiobutton(options_frame, text="Save all data in one file with state timezone separation", 
                                   variable=output_option, value=3).pack(anchor=W, padx=15)
                    
                    # Create a frame for the buttons
                    btn_frame = Frame(timezone_window)
                    btn_frame.pack(fill=X, padx=10, pady=10)
                    
                    # Process button
                    def process_timezones():
                        # Get selected states
                        selected_states = {state: var.get() for state, var in state_vars.items()}
                        selected_states = [state for state, selected in selected_states.items() if selected]
                        
                        if not selected_states:
                            messagebox.showwarning("Warning", "No states selected!")
                            return
                        
                        # Ask for save location
                        from tkinter import filedialog
                        save_dir = filedialog.askdirectory(title="Select Directory to Save Files")
                        if not save_dir:  # User cancelled
                            return
                            
                        # Create output folder
                        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                        folder_name = f"timezone_separated_{timestamp}"
                        output_folder = os.path.join(save_dir, folder_name)
                        os.makedirs(output_folder, exist_ok=True)
                        
                        # Create a progress window
                        progress_window = Toplevel(timezone_window)
                        progress_window.title("Saving Data")
                        progress_window.geometry("400x150")
                        progress_window.transient(timezone_window)
                        progress_window.grab_set()
                        
                        progress_bar = ttk.Progressbar(progress_window, orient="horizontal", 
                                                     length=300, mode="determinate")
                        progress_bar.pack(pady=20)
                        
                        status_label = Label(progress_window, text="Processing data...")
                        status_label.pack(pady=10)
                        
                        # Process based on selected option
                        try:
                            # Filter data for selected states
                            filtered_df = all_df[all_df['State'].isin(selected_states)]
                            
                            if output_option.get() == 1:  # Save data separately for each state
                                # Process each state
                                total_states = len(selected_states)
                                for i, state in enumerate(selected_states):
                                    # Update progress
                                    progress_value = (i / total_states) * 100
                                    progress_bar['value'] = progress_value
                                    status_label.config(text=f"Processing {state}...")
                                    progress_window.update()
                                    
                                    # Filter data for this state
                                    state_df = filtered_df[filtered_df['State'] == state]
                                    
                                    # Skip if no data
                                    if len(state_df) == 0:
                                        continue
                                    
                                    # Create state file path
                                    state_file = os.path.join(output_folder, f"{state}.xlsx")
                                    
                                    # Save data
                                    with pd.ExcelWriter(state_file, engine='openpyxl') as writer:
                                        state_df.to_excel(writer, index=False)
                                        worksheet = writer.sheets['Sheet1']
                                        self.apply_center_alignment(worksheet)
                            
                            elif output_option.get() == 2:  # Save data by timezone
                                # Create inverse mapping from state to timezone
                                state_to_tz = {}
                                for tz, states in timezones.items():
                                    for state in states:
                                        state_to_tz[state] = tz
                                
                                # Group by timezone
                                timezone_dfs = {}
                                for state in selected_states:
                                    tz = state_to_tz.get(state)
                                    if tz not in timezone_dfs:
                                        timezone_dfs[tz] = pd.DataFrame()
                                    
                                    # Filter data for this state
                                    state_df = filtered_df[filtered_df['State'] == state]
                                    
                                    # Concat with timezone data
                                    timezone_dfs[tz] = pd.concat([timezone_dfs[tz], state_df], ignore_index=True)
                                
                                # Save each timezone
                                total_timezones = len(timezone_dfs)
                                for i, (tz, tz_df) in enumerate(timezone_dfs.items()):
                                    # Update progress
                                    progress_value = (i / total_timezones) * 100
                                    progress_bar['value'] = progress_value
                                    status_label.config(text=f"Processing {tz} timezone...")
                                    progress_window.update()
                                    
                                    # Skip if no data
                                    if len(tz_df) == 0:
                                        continue
                                    
                                    # Create timezone file path
                                    tz_file = os.path.join(output_folder, f"{tz}_timezone.xlsx")
                                    
                                    # Save data
                                    with pd.ExcelWriter(tz_file, engine='openpyxl') as writer:
                                        tz_df.to_excel(writer, index=False)
                                        worksheet = writer.sheets['Sheet1']
                                        self.apply_center_alignment(worksheet)
                            
                            else:  # Save all data in one file
                                # Create output file path
                                output_file = os.path.join(output_folder, "all_states_by_timezone.xlsx")
                                
                                # Create Excel writer
                                with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                                    # Process each state
                                    total_states = len(selected_states)
                                    for i, state in enumerate(selected_states):
                                        # Update progress
                                        progress_value = (i / total_states) * 100
                                        progress_bar['value'] = progress_value
                                        status_label.config(text=f"Processing {state}...")
                                        progress_window.update()
                                        
                                        # Filter data for this state
                                        state_df = filtered_df[filtered_df['State'] == state]
                                        
                                        # Skip if no data
                                        if len(state_df) == 0:
                                            continue
                                        
                                        # Get state name and timezone
                                        state_name = self.state_mapping.get(state, state)
                                        timezone = self.state_to_timezone.get(state, "Unknown")
                                        
                                        # Save data to sheet (ensure sheet name is valid)
                                        sheet_name = f"{state}_{timezone}"  # Use underscore to avoid invalid chars
                                        if len(sheet_name) > 31:  # Excel has 31 char limit on sheet names
                                            sheet_name = sheet_name[:31]
                                        state_df.to_excel(writer, sheet_name=sheet_name, index=False)
                                        
                                        # Apply center alignment
                                        worksheet = writer.sheets[sheet_name]
                                        self.apply_center_alignment(worksheet)
                            
                            # Show success message
                            messagebox.showinfo("Success", f"Data saved to folder:\n{output_folder}")
                            
                        except Exception as e:
                            messagebox.showerror("Error", f"An error occurred: {str(e)}")
                        finally:
                            progress_window.destroy()
                            timezone_window.destroy()
                    
                    ttk.Button(btn_frame, text="Process", command=process_timezones).pack(side=RIGHT, padx=5)
                    ttk.Button(btn_frame, text="Cancel", 
                             command=timezone_window.destroy).pack(side=RIGHT, padx=5)
                    
                except Exception as e:
                    messagebox.showerror("Error", f"An error occurred while reading sheets: {str(e)}")
                    sheet_window.destroy()
            
            process_btn = Button(button_frame, text="Process", command=process_sheets)
            process_btn.pack(side=RIGHT, padx=5)
            
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
            return

    def toggle_dark_mode(self):
        """Toggle between light and dark mode"""
        mode = "dark" if self.dark_mode.get() else "light"
        colors = self.color_schemes[mode]
        
        # Configure ttk styles for dark mode
        style = ttk.Style()
        if mode == "dark":
            style.theme_use("clam")  # Use a theme that supports customization
            style.configure("TFrame", background=colors["bg"])
            style.configure("Dark.TFrame", background=colors["bg"])
            style.configure("TLabel", background=colors["bg"], foreground=colors["fg"])
            style.configure("TButton", background=colors["button_bg"], foreground=colors["fg"])
            style.map("TButton", background=[('active', colors["highlight_bg"])], 
                     foreground=[('active', colors["highlight_fg"])])
            style.configure("TCheckbutton", background=colors["bg"], foreground=colors["fg"])
            style.configure("Dark.TCheckbutton", background=colors["bg"], foreground=colors["fg"])
            style.map("TCheckbutton", background=[('active', colors["highlight_bg"])])
            style.configure("TRadiobutton", background=colors["bg"], foreground=colors["fg"])
            style.map("TRadiobutton", background=[('active', colors["highlight_bg"])])
            
            # Fix LabelFrame header text
            style.configure("TLabelframe.Label", foreground=colors["fg"], background=colors["bg"])
            style.configure("TLabelframe", foreground=colors["fg"], background=colors["bg"])
        else:
            # Reset to default theme for light mode
            style.theme_use("default")
        
        # Apply colors to main window
        self.root.configure(bg=colors["bg"])
        
        # Apply to scrolledtext widgets
        for widget in [self.keywords_text, self.services_text, self.locations_text, self.console]:
            widget.configure(bg=colors["text_bg"], fg=colors["text_fg"])
            widget.configure(insertbackground=colors["fg"])  # Cursor color
        
        # Apply to buttons in the main window - search recursively for all Button widgets
        for widget in self.root.winfo_children():
            self._apply_button_colors(widget, colors)
        
        # Apply to data tools window if it exists
        if hasattr(self, 'data_tools_window') and self.data_tools_window.winfo_exists():
            self.data_tools_window.configure(bg=colors["bg"])
            
            # Apply to all widgets in the data tools window
            for widget in self.data_tools_window.winfo_children():
                self._apply_button_colors(widget, colors)
            
            # Apply the dark mode to all widgets in the Data Tools window
            self._apply_dark_mode_to_data_tools(self.data_tools_window, colors)
    
    def _apply_button_colors(self, widget, colors):
        """Helper method to apply colors to button widgets recursively"""
        try:
            if widget.winfo_class() == 'Button':
                widget.configure(
                    bg=colors["button_bg"], 
                    fg=colors["fg"],
                    activebackground=colors["highlight_bg"],
                    activeforeground=colors["highlight_fg"],
                    relief=RAISED,  # Make buttons stand out more
                    borderwidth=2
                )
            
            # Process children recursively
            for child in widget.winfo_children():
                self._apply_button_colors(child, colors)
        except (tk.TclError, AttributeError) as e:
            # Ignore errors for widgets that don't support these operations
            pass


    def auto_arrange_all_columns_with_ai(self, df):
        """AI-enhanced method to arrange columns with multiple AI options"""
        try:
            # Import modules for threading
            import threading
            import time
            
            # Create a progress window
            progress_window = Toplevel(self.data_tools_window)
            progress_window.title("Processing Data")
            progress_window.geometry("500x200")
            progress_window.transient(self.data_tools_window)
            progress_window.grab_set()
            
            # Add progress bar and status label
            Label(progress_window, text="Processing data with selected features...", 
                 font=('Arial', 12, 'bold')).pack(pady=(15, 10))
            
            progress = ttk.Progressbar(progress_window, orient="horizontal", 
                                     length=400, mode="determinate")
            progress.pack(pady=10)
            
            status_label = Label(progress_window, text="Starting basic column arrangement...", 
                               font=('Arial', 10))
            status_label.pack(pady=5)
            
            detail_label = Label(progress_window, text="", font=('Arial', 9, 'italic'))
            detail_label.pack(pady=5)
            
            # Add cancel button
            self.processing_cancelled = False
            
            def cancel_processing():
                self.processing_cancelled = True
                status_label.config(text="Cancelling operation...")
                
            cancel_btn = Button(progress_window, text="Cancel", command=cancel_processing)
            cancel_btn.pack(pady=10)
            
            # Update window to show initial state
            progress_window.update()
            
            # Function to update progress in a thread-safe way
            def update_progress(value, status_text, detail_text=""):
                if not self.processing_cancelled:
                    progress['value'] = value * 100  # Convert 0-1 to 0-100
                    status_label.config(text=status_text)
                    detail_label.config(text=detail_text)
                    progress_window.update()
            
            # First apply the basic arrangement
            update_progress(0.1, "Applying basic column arrangement...")
            df = self.auto_arrange_all_columns(df)
            
            if self.processing_cancelled:
                progress_window.destroy()
                return df
                
            if not self.use_ai_var.get() and not hasattr(self, 'temp_use_ai_process'):
                update_progress(1.0, "Processing complete!")
                time.sleep(1)  # Brief pause to show completion
                progress_window.destroy()
                return df
            
            # Track progress stages
            progress_stages = []
            current_stage = 0
            
            # Calculate how many stages we'll have
            if (self.use_deepseek_var.get() or self.use_llama_var.get()) and (hasattr(self, 'temp_use_ai_process') and self.temp_use_ai_process):
                progress_stages.append("AI services")
            
            if hasattr(self, 'temp_use_transformer') and self.temp_use_transformer:
                progress_stages.append("Sentence Transformers")
            
            if hasattr(self, 'temp_use_web_verify') and self.temp_use_web_verify:
                progress_stages.append("Web Verification")
            
            if hasattr(self, 'temp_use_geocoding') and self.temp_use_geocoding:
                progress_stages.append("Geocoding")
            
            # Calculate progress weights
            total_stages = len(progress_stages) + 1  # +1 for basic arrangement
            progress_per_stage = 1.0 / total_stages if total_stages > 0 else 1.0
            
            # Base progress is from completing the arrangement stage
            base_progress = progress_per_stage
            
            # Use existing AI options (Deepseek/Llama) if selected
            if (self.use_deepseek_var.get() or self.use_llama_var.get()) and (hasattr(self, 'temp_use_ai_process') and self.temp_use_ai_process):
                update_progress(base_progress, "Processing with AI services...", "Using advanced AI to organize columns")
                df = self.process_with_api_ai(df)
                progress_window.update()
                
                if self.processing_cancelled:
                    progress_window.destroy()
                    return df
                
                current_stage += 1
                base_progress = (current_stage + 1) * progress_per_stage
            
            # Use Sentence Transformers if selected via the feature window
            if hasattr(self, 'temp_use_transformer') and self.temp_use_transformer:
                update_progress(base_progress, "Applying Sentence Transformers...", "Standardizing company names and addresses")
                
                # Define a progress callback for the transformer process
                def transformer_progress_callback(prog_value, detail):
                    # Scale the progress to fit within this stage
                    stage_progress = base_progress + (prog_value * progress_per_stage)
                    update_progress(stage_progress, "Applying Sentence Transformers...", detail)
                
                # Call with progress callback
                df = self.process_with_sentence_transformer(df, progress_callback=transformer_progress_callback)
                
                if self.processing_cancelled:
                    progress_window.destroy()
                    return df
                
                current_stage += 1
                base_progress = (current_stage + 1) * progress_per_stage
            
            # Use web verification if selected via the feature window
            if hasattr(self, 'temp_use_web_verify') and self.temp_use_web_verify:
                update_progress(base_progress, "Verifying business information...", "Using web search to validate data")
                
                # Define a progress callback for the web verification process
                def web_progress_callback(prog_value, detail):
                    # Scale the progress to fit within this stage
                    stage_progress = base_progress + (prog_value * progress_per_stage)
                    update_progress(stage_progress, "Verifying business information...", detail)
                
                # Call with progress callback
                df = self.verify_with_web_search(df, progress_callback=web_progress_callback)
                
                if self.processing_cancelled:
                    progress_window.destroy()
                    return df
                
                current_stage += 1
                base_progress = (current_stage + 1) * progress_per_stage
            
            # Use geocoding verification if selected via the feature window
            if hasattr(self, 'temp_use_geocoding') and self.temp_use_geocoding:
                update_progress(base_progress, "Geocoding addresses...", "Standardizing addresses with OpenStreetMap data")
                df = self.verify_with_geocoding(df)
                progress_window.update()
            
            # Complete processing
            update_progress(1.0, "Processing complete!", "All selected features have been applied")
            time.sleep(1)  # Brief pause to show completion
            progress_window.destroy()
            
            return df
            
        except Exception as e:
            print(f"Error in AI column arrangement: {str(e)}")
            try:
                # Try to close the progress window if it exists
                if 'progress_window' in locals() and progress_window.winfo_exists():
                    progress_window.destroy()
            except:
                pass
            messagebox.showerror("Processing Error", f"An error occurred: {str(e)}")
            return self.auto_arrange_all_columns(df)


    def process_with_api_ai(self, df):
        """Process data using API-based AI services"""
        try:
            if self.use_deepseek_var.get():
                api_key = self.deepseek_api_key.get()
                if api_key == self.default_deepseek_api:
                    pass
                elif not api_key:
                    messagebox.showwarning("API Key Required", "Using default Deepseek API key.")
                    self.deepseek_api_key.set(self.default_deepseek_api)
                    
            elif self.use_llama_var.get():
                api_key = self.llama_api_key.get()
                if api_key == self.default_llama_api:
                    pass
                elif not api_key:
                    messagebox.showwarning("API Key Required", "Using default Llama API key.")
                    self.llama_api_key.set(self.default_llama_api)
            
            # For now, return the DataFrame unchanged
            return df
            
        except Exception as e:
            print(f"Error in API AI processing: {str(e)}")
            return df


    def process_with_sentence_transformer(self, df, progress_callback=None):
        """Dummy implementation of sentence transformer processing"""
        if progress_callback:
            progress_callback(100, "Sentence transformer not available")
            
        print("Sentence transformer processing is not available due to compatibility issues.")
        print("Returning original data without AI enhancement.")
        messagebox.showinfo("AI Processing Disabled", 
                           "Sentence transformer AI processing is disabled due to dependency issues.\n\n"
                           "To enable this feature, install NumPy 1.24.3 and sentence-transformers:\n"
                           "pip install numpy==1.24.3\n"
                           "pip install sentence-transformers")
        
        # Just return the original dataframe
        return df


    def extract_city_state_zip(self, address_data):
        """Extract company name, address, city, state, zip and phone from input data"""
        try:
            # Initialize default values
            company_name = "N/A"
            street_address = "N/A"
            city = "N/A"
            state = "N/A"
            zip_code = "N/A"
            phone = "N/A"

            if isinstance(address_data, str):
                # Clean and standardize input
                address_data = address_data.strip()
                
                # First try to extract known phone number formats
                phone_patterns = [
                    r'\(?\d{3}\)?[-.\s]?\d{3}[-\s]?\d{4}',  # (xxx) xxx-xxxx or xxx-xxx-xxxx
                    r'\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b'       # xxx xxx xxxx
                ]
                
                for pattern in phone_patterns:
                    phone_match = re.search(pattern, address_data)
                    if phone_match:
                        phone = phone_match.group().strip()
                        address_data = address_data.replace(phone, '').strip()
                        break

                # Split data by commas and clean each part
                parts = [p.strip() for p in address_data.split(',') if p.strip()]
                
                # Look for reference/ID numbers at the start (usually before the company name)
                if parts and parts[0].strip().isdigit():
                    parts = parts[1:]
                
                if parts:
                    # Extract company name (first part that's not a number or address)
                    company_pattern = r'^(?!\d+\s|.*\d{5})[A-Za-z0-9\s&\'-]+$'
                    if re.match(company_pattern, parts[0]):
                        company_name = parts[0]
                        parts = parts[1:]
                    
                    # Look for state and ZIP
                    for i, part in enumerate(parts):
                        # Look for state abbreviation
                        state_match = re.search(r'\b([A-Z]{2})\b', part)
                        if state_match:
                            state = state_match.group(1)
                            
                            # Look for ZIP code
                            zip_match = re.search(r'\b(\d{5}(?:-\d{4})?)\b', part)
                            if zip_match:
                                zip_code = zip_match.group(1)
                            else:
                                # Check next part for ZIP if it exists
                                if i + 1 < len(parts):
                                    zip_match = re.search(r'\b(\d{5}(?:-\d{4})?)\b', parts[i + 1])
                                    if zip_match:
                                        zip_code = zip_match.group(1)
                            
                            # City is usually in the same part as state or before it
                            city_part = part.replace(state, '').strip()
                            if city_part and not city_part.isdigit():
                                city = city_part
                            elif i > 0:
                                city = parts[i - 1].strip()
                            
                            # Street address is everything before city
                            if i > 1:
                                street_parts = []
                                for p in parts[:i-1]:
                                    # Only include parts that look like addresses
                                    if any(x in p.lower() for x in ['st', 'ave', 'rd', 'ln', 'dr', 'blvd', 'way', 'ct']):
                                        street_parts.append(p)
                                if street_parts:
                                    street_address = ', '.join(street_parts)
                            break

                # Clean up any remaining artifacts
                for field in [company_name, street_address, city, state, zip_code, phone]:
                    if isinstance(field, str):
                        field = field.strip(' ,"')
                        if field.isdigit() and len(field) != 5:  # Not a ZIP code
                            field = "N/A"

                # Validate state
                if state != "N/A" and len(state) == 2:
                    state = state.upper()

                return {
                    'company_name': company_name,
                    'street_address': street_address,
                    'city': city,
                    'state': state,
                    'zip_code': zip_code,
                    'phone': phone
                }

        except Exception as e:
            print(f"Error extracting address components: {str(e)}")
            return {
                'company_name': "N/A",
                'street_address': "N/A",
                'city': "N/A",
                'state': "N/A",
                'zip_code': "N/A",
                'phone': "N/A"
            }

def remove_duplicates(data, column_name):
    """
    Remove duplicates from the data based on a specific column.
    
    Args:
        data (list of dict): The data to process
        column_name (str): The column to check for duplicates
        
    Returns:
        list of dict: Data with duplicates removed
    """
    seen = set()
    unique_data = []
    
    for item in data:
        # Get the value from the specified column
        value = item.get(column_name)
        
        # If value is not seen before, add to unique data
        if value not in seen:
            seen.add(value)
            unique_data.append(item)
            
    return unique_data

if __name__ == "__main__":
    try:
        root = Tk()
        app = ScraperGUI(root)
        root.mainloop()
    except Exception as e:
        print(f"Error starting application: {str(e)}")
        if 'root' in locals():
            root.destroy()