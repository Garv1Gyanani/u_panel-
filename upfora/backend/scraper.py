import asyncio
import re
import requests
from urllib.parse import urlparse, unquote_plus


def resolve_url(url):
    if not url:
        return url
    try:
        r = requests.get(url, allow_redirects=True, timeout=10,
                         headers={'User-Agent': 'Mozilla/5.0'})
        if r.url != url:
            return r.url
    except:
        pass
    return url


def extract_place_info(url):
    info = {
        'name': '', 'address': '', 'place_id': '', 'lat': '', 'lng': '',
        'rating': '', 'reviews': '', 'phone': '', 'website': ''
    }
    path = urlparse(url).path

    m = re.search(r'/place/([^/@]+)', path)
    if m:
        name_raw = unquote_plus(m.group(1))
        name_raw = name_raw.replace('+', ' ').replace('%26', '&')
        name_raw = re.sub(r'[!@].*$', '', name_raw)
        info['name'] = name_raw.strip()

    m = re.search(r'/@(-?\d+\.\d+),(-?\d+\.\d+)', path)
    if m:
        info['lat'] = m.group(1)
        info['lng'] = m.group(2)

    return info


async def resolve_url_browser(url, timeout_ms=15000):
    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            ctx = await browser.new_context(
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                locale='en-US'
            )
            page = await ctx.new_page()
            await page.goto(url, wait_until='domcontentloaded', timeout=timeout_ms)
            await asyncio.sleep(2)
            final = page.url
            await browser.close()
            return final
    except Exception:
        return url


async def scrape_detail_panel(page):
    print("[Scraper] Starting detail panel extraction...")
    
    # Run the heavy selectors and iteration entirely in-browser to avoid IPC overhead
    js_extract = """
    () => {
        let name = '';
        const h1Els = Array.from(document.querySelectorAll('h1'));
        for (const h1 of h1Els) {
            const text = h1.textContent.trim();
            if (text && text !== "Results") {
                name = text;
                break;
            }
        }

        let rating = '';
        let reviews = '';
        const ratingEl = document.querySelector('div.F7nice');
        if (ratingEl) {
            const ratingSpan = ratingEl.querySelector('span[aria-hidden="true"]');
            if (ratingSpan) {
                rating = ratingSpan.textContent.trim();
            }
            const reviewsSpan = ratingEl.querySelector('span[aria-label*="reviews"]');
            if (reviewsSpan) {
                const label = reviewsSpan.getAttribute('aria-label') || '';
                const m = label.match(/([\\d,]+)/);
                if (m) {
                    reviews = m[1].replace(/,/g, '').trim();
                }
            }
        }
        if (!reviews) {
            const btnSpan = document.querySelector('button[aria-label*="reviews"]');
            if (btnSpan) {
                const label = btnSpan.getAttribute('aria-label') || '';
                const m = label.match(/([\\d,]+)\\s*reviews/);
                if (m) {
                    reviews = m[1].replace(/,/g, '').trim();
                }
            }
        }

        const catEl = document.querySelector('button[jsaction*="category"]');
        const category = catEl ? catEl.textContent.trim() : '';

        const addrEl = document.querySelector('button[data-item-id="address"]');
        const address = addrEl ? addrEl.textContent.trim() : '';

        const phoneEl = document.querySelector('button[data-item-id^="phone:tel:"]');
        const phone = phoneEl ? phoneEl.textContent.trim() : '';

        const webEl = document.querySelector('a[data-item-id="authority"]');
        const website = webEl ? webEl.getAttribute('href') : '';

        const plusEl = document.querySelector('[data-item-id="oloc"]');
        const plus_code = plusEl ? plusEl.textContent.trim() : '';

        const serviceWords = ["Dine-in", "Takeaway", "Delivery", "Dine in", "No-contact delivery", "Curbside pickup"];
        const services = [];
        document.querySelectorAll('div').forEach(div => {
            const text = div.textContent.trim();
            if (serviceWords.includes(text) && div.children.length === 0) {
                if (!services.includes(text)) {
                    services.push(text);
                }
            }
        });

        const platforms = [];
        const platformKeywords = ['zomato', 'swiggy', 'ubereats', 'foodpanda', 'grubhub', 'doordash'];
        document.querySelectorAll('a').forEach(link => {
            const href = link.getAttribute('href') || '';
            const label = link.getAttribute('aria-label') || '';
            const text = link.textContent || '';
            for (const kw of platformKeywords) {
                if (href.toLowerCase().includes(kw) || label.toLowerCase().includes(kw) || text.toLowerCase().includes(kw)) {
                    if (!platforms.includes(href)) {
                        platforms.push(href);
                    }
                    break;
                }
            }
        });

        const competitors = [];
        document.querySelectorAll('div.Ymd7jc').forEach(el => {
            const ariaLabel = el.getAttribute('aria-label');
            if (ariaLabel) {
                const parts = ariaLabel.split('·');
                if (parts.length >= 1) {
                    const compName = parts[0].trim();
                    let compRating = "";
                    let compReviews = "";
                    let compCat = "";
                    for (let i = 1; i < parts.length; i++) {
                        const part = parts[i].trim();
                        if (part.includes('stars')) {
                            compRating = part.replace('stars', '').trim();
                        } else if (part.includes('reviews')) {
                            compReviews = part.replace('reviews', '').replace(/,/g, '').trim();
                        } else {
                            compCat = part;
                        }
                    }
                    competitors.push({
                        name: compName,
                        rating: compRating,
                        reviews: compReviews,
                        category: compCat
                    });
                }
            }
        });

        let hours = '';
        const copyHoursBtn = document.querySelector('button[aria-label*="Copy open hours"]');
        if (copyHoursBtn) {
            const label = copyHoursBtn.getAttribute('aria-label') || '';
            hours = label.replace(', Copy open hours', '').trim();
        } else {
            const hoursIcon = document.querySelector('span[aria-label="Hours"]');
            if (hoursIcon && hoursIcon.parentElement) {
                hours = hoursIcon.parentElement.textContent.trim();
            }
        }

        let owner_note = '';
        const ownerSection = document.querySelector('div[class*="owner"]');
        if (ownerSection) {
            owner_note = ownerSection.textContent.replace('From the owner', '').trim();
        } else {
            for (const div of Array.from(document.querySelectorAll('div'))) {
                const txt = div.textContent.trim();
                if (txt.includes('From the owner') && div.children.length === 0) {
                    owner_note = txt.replace('From the owner', '').trim();
                    break;
                }
            }
        }

        return {
            name, rating, reviews, category, address, phone, website, plus_code,
            services, platforms, competitors, hours, owner_note
        };
    }
    """
    
    extracted = await page.evaluate(js_extract)
    
    info = {
        'name': extracted.get('name', ''),
        'rating': extracted.get('rating', ''),
        'reviews': extracted.get('reviews', ''),
        'category': extracted.get('category', ''),
        'address': extracted.get('address', ''),
        'phone': extracted.get('phone', ''),
        'website': extracted.get('website', ''),
        'plus_code': extracted.get('plus_code', ''),
        'services': extracted.get('services', []),
        'platforms': extracted.get('platforms', []),
        'competitors': extracted.get('competitors', []),
        'reviews_list': [],
        'hours': extracted.get('hours', ''),
        'owner_note': extracted.get('owner_note', '')
    }
    
    # Post-processing / cleaning in Python
    if info['address']:
        info['address'] = re.sub(r'^[^\w\s\d,.-]+', '', info['address']).strip()
    if info['phone']:
        info['phone'] = re.sub(r'^[^\w\s\d,.-]+', '', info['phone']).strip()
    if info['plus_code']:
        info['plus_code'] = re.sub(r'^[^\w\s\d,+-]+', '', info['plus_code']).strip()
    if info['hours']:
        info['hours'] = re.sub(r'^[^\w\s\d,.-]+', '', info['hours']).strip()

    print(f"[Scraper] Business Name: '{info['name']}'")
    print(f"[Scraper] Rating: '{info['rating']}', Reviews Count: '{info['reviews']}'")
    print(f"[Scraper] Category: '{info['category']}'")
    print(f"[Scraper] Address: '{info['address']}'")
    print(f"[Scraper] Phone: '{info['phone']}'")
    print(f"[Scraper] Website: '{info['website']}'")
    print(f"[Scraper] Plus Code: '{info['plus_code']}'")
    print(f"[Scraper] Services: {info['services']}")
    print(f"[Scraper] External Platforms: {info['platforms']}")
    print(f"[Scraper] Found {len(info['competitors'])} competitors.")
    print(f"[Scraper] Hours: '{info['hours']}'")
    if info['owner_note']:
        print(f"[Scraper] Owner Note: '{info['owner_note']}'")

    # 13. Reviews list (up to 15)
    print("[Scraper] Clicking Reviews tab...")
    reviews_tab = await page.query_selector('button[aria-label*="Reviews"], button:has-text("Reviews"), div[role="tab"] button:has-text("Reviews")')
    if reviews_tab:
        try:
            await reviews_tab.click()
            # Fast wait for review cards to render
            try:
                await page.wait_for_selector('div.jftiEf', timeout=5000)
            except:
                pass
            
            containers = await page.query_selector_all('div.dS8AEf')
            container = None
            for c in containers:
                cards_count = await c.query_selector_all('div.jftiEf')
                if len(cards_count) > 0:
                    container = c
                    break
            if not container and containers:
                container = containers[-1]
                
            if container:
                seen_reviews = set()
                scroll_attempts = 0
                max_scrolls = 15
                
                # Expand "See more" buttons instantly on each scroll attempt in JS
                expand_js = """
                () => {
                    const buttons = document.querySelectorAll('button.w8nwRe, button[aria-label="See more"]');
                    buttons.forEach(btn => btn.click());
                }
                """
                
                # Extract reviews in JS to avoid individual card IPC calls
                extract_reviews_js = """
                () => {
                    const cards = document.querySelectorAll('div.jftiEf');
                    const list = [];
                    cards.forEach(card => {
                        const authorEl = card.querySelector('button.al6Kxe, div.d4r55, .X5Oi4c');
                        const author = authorEl ? authorEl.textContent.trim() : '';
                        
                        const dateEl = card.querySelector('span.rsqawe');
                        const date_text = dateEl ? dateEl.textContent.trim() : '';
                        
                        const textEl = card.querySelector('span.wiI7pd');
                        const text = textEl ? textEl.textContent.trim() : '';
                        
                        let rating = '';
                        const ratingEl = card.querySelector('span[aria-label*="star"]');
                        if (ratingEl) {
                            const lbl = ratingEl.getAttribute('aria-label') || '';
                            const m = lbl.match(/(\\d)/);
                            if (m) rating = m[1];
                        }
                        
                        if (author) {
                            list.push({ author, rating, date: date_text, text });
                        }
                    });
                    return list;
                }
                """
                
                print("[Scraper] Starting scroll loop for reviews...")
                while len(info['reviews_list']) < 15 and scroll_attempts < max_scrolls:
                    try:
                        await page.evaluate(expand_js)
                    except:
                        pass
                    
                    try:
                        scraped_reviews = await page.evaluate(extract_reviews_js)
                    except Exception as e:
                        print(f"[Scraper] JS review extraction error: {e}")
                        scraped_reviews = []
                        
                    new_added = 0
                    for r in scraped_reviews:
                        author = r.get('author', '')
                        date_text = r.get('date', '')
                        key = f"{author} | {date_text}"
                        if not author or key in seen_reviews:
                            continue
                                
                        seen_reviews.add(key)
                        print(f"[Scraper] Scraped review {len(info['reviews_list']) + 1}: Author='{author.split('Local Guide')[0].strip()}', Rating='{r.get('rating')}'")
                        info['reviews_list'].append({
                            'author': author,
                            'rating': r.get('rating', ''),
                            'date': date_text,
                            'text': r.get('text', '')
                        })
                        new_added += 1
                        if len(info['reviews_list']) >= 15:
                            break
                            
                    if len(info['reviews_list']) >= 15:
                        break
                        
                    # Scroll container to its scrollHeight
                    await container.evaluate('el => el.scrollTop = el.scrollHeight')
                    scroll_attempts += 1
                    await asyncio.sleep(0.6)
            else:
                print("[Scraper] Reviews container dS8AEf not found.")
        except Exception as e:
            print(f"[Scraper] Error extracting reviews: {e}")
    else:
        print("[Scraper] Reviews tab button not found.")
            
    print(f"[Scraper] Detail panel extraction complete. Total reviews: {len(info['reviews_list'])}")
    return info


async def scrape_place(url, timeout_ms=60000):
    print(f"[Scraper] scrape_place called with URL: '{url}'")
    resolved = resolve_url(url)
    print(f"[Scraper] Resolved URL: '{resolved}'")
    info = extract_place_info(resolved)
    print(f"[Scraper] Extracted place info name: '{info.get('name')}'")

    if not info['name']:
        print("[Scraper] Business name empty from resolved URL, attempting browser-based URL resolution...")
        resolved = await resolve_url_browser(url)
        info = extract_place_info(resolved)
        print(f"[Scraper] Browser-resolved URL: '{resolved}' name: '{info.get('name')}'")

    lat = info.get('lat', '')
    lng = info.get('lng', '')

    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            print("[Scraper] Launching browser instance...")
            browser = await p.chromium.launch(headless=True)
            ctx = await browser.new_context(
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                locale='en-US',
                viewport={'width': 1440, 'height': 900}
            )
            page = await ctx.new_page()
            
            print(f"[Scraper] Opening resolved URL: '{resolved}'...")
            await page.goto(resolved, wait_until='domcontentloaded', timeout=timeout_ms)
            
            # Wait for content or search result links fast
            try:
                await page.wait_for_selector('h1, a[href*="/place/"]', timeout=10000)
            except:
                pass
            
            try:
                btn = await page.query_selector('button:has-text("Accept all")')
                if btn:
                    print("[Scraper] Cookie consent popup found, clicking Accept...")
                    await btn.click()
                    await asyncio.sleep(1)
            except:
                pass
                
            h1_el = await page.query_selector('h1')
            title_text = await h1_el.text_content() if h1_el else ""
            if not title_text or "Results" in title_text or not info.get('name'):
                print("[Scraper] Direct details page not open. Constructing fallback search query...")
                search_query = requests.utils.quote(info.get('name') or 'business')
                coords = f"/@{lat},{lng},15z" if lat and lng else ""
                search_url = f"https://www.google.com/maps/search/{search_query}{coords}"
                
                print(f"[Scraper] Loading search fallback: '{search_url}'...")
                await page.goto(search_url, wait_until='domcontentloaded', timeout=timeout_ms)
                
                try:
                    await page.wait_for_selector('h1, a[href*="/place/"]', timeout=10000)
                except:
                    pass
                
                h1_el = await page.query_selector('h1')
                title_text = await h1_el.text_content() if h1_el else ""
                if "Results" in title_text or not title_text:
                    print("[Scraper] Search list detected. Clicking first search result...")
                    links = await page.query_selector_all('a[href*="/place/"]')
                    if links:
                        await links[0].click()
                        # Wait for details panel h1
                        try:
                            await page.wait_for_selector('h1:not(:has-text("Results"))', timeout=10000)
                        except:
                            pass
                        
            # Wait for detail panel to fully load (e.g. Reviews tab button)
            try:
                print("[Scraper] Waiting for details panel reviews tab to load...")
                await page.wait_for_selector('button[aria-label*="Reviews"], button:has-text("Reviews"), div[role="tab"] button:has-text("Reviews")', timeout=10000)
            except Exception as e:
                print(f"[Scraper] Warning: details panel reviews tab not loaded: {e}")
                
            scraped = await scrape_detail_panel(page)
            info.update(scraped)
            
            await browser.close()
            print("[Scraper] Browser closed successfully.")
    except Exception as e:
        print(f"[Scraper] Error in scrape_place: {e}")
        
    return info


async def scrape_search(query, max_results=15, timeout_ms=60000):
    print(f"[Scraper] scrape_search called with query: '{query}', max_results: {max_results}")
    results = []
    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            print("[Scraper] Launching search browser instance...")
            browser = await p.chromium.launch(headless=True)
            ctx = await browser.new_context(
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                locale='en-US',
                viewport={'width': 1440, 'height': 900}
            )
            page = await ctx.new_page()
            
            search_url = 'https://www.google.com/maps/search/' + requests.utils.quote(query)
            print(f"[Scraper] Navigating to search URL: '{search_url}'...")
            await page.goto(search_url, wait_until='domcontentloaded', timeout=timeout_ms)
            
            try:
                await page.wait_for_selector('a[href*="/place/"]', timeout=15000)
            except:
                pass
            
            try:
                btn = await page.query_selector('button:has-text("Accept all")')
                if btn:
                    print("[Scraper] Cookie consent popup found, clicking Accept...")
                    await btn.click()
                    await asyncio.sleep(1)
            except:
                pass
                
            links = await page.query_selector_all('a[href*="/place/"]')
            print(f"[Scraper] Found {len(links)} links. Processing up to {max_results} results...")
            seen_names = set()
            
            for link in links:
                if len(results) >= max_results:
                    break
                    
                name = await link.get_attribute('aria-label') or ''
                if not name or name in seen_names:
                    continue
                seen_names.add(name)
                
                try:
                    print(f"\n[Scraper] Click-scraping search item: '{name}'...")
                    await link.click()
                    
                    # Wait for Reviews tab on the detail panel to appear (indicates detail page loaded)
                    try:
                        await page.wait_for_selector('button[aria-label*="Reviews"], button:has-text("Reviews")', timeout=5000)
                    except:
                        pass
                    
                    scraped = await scrape_detail_panel(page)
                    results.append(scraped)
                except Exception as e:
                    print(f"[Scraper] Error clicking/scraping {name}: {e}")
                    
            await browser.close()
            print("[Scraper] Search browser closed successfully.")
    except Exception as e:
        print(f"[Scraper] Error in scrape_search: {e}")
        
    return {'results': results, 'total': len(results)}
