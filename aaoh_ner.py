import csv
import os
import tkinter
from tkinter import Frame
from tkinter import Text
from tkinter import Entry
from tkinter import WORD
from tkinter import INSERT
from tkinter import END
from tkinter import StringVar
from tkinter import Button
from tkinter import Label
from threading import Thread
import glob
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter
from geopy.exc import GeocoderTimedOut, GeocoderServiceError, GeocoderUnavailable
import spacy

nlp = spacy.load("en_core_web_sm")
interview_text = ""
interview_locations = []

# Creates the window where the transcript(Left) and locations(Right) will be shown
class Window:
    def __init__(self, key):
        self.window = tkinter.Tk()
        self.window.title('AAOH')
        self.window.lift()
        self.window.attributes('-topmost', True)
        self.window.after_idle(self.window.attributes, '-topmost', False)

        # used for the search function
        self.matches = 0
        self.counter = 1
        self.found_words = []

        screen_width = self.window.winfo_screenwidth()
        screen_height = self.window.winfo_screenheight()
        self.window.geometry(f"{int(screen_width * .75)}x{int(screen_height * .75)}+{0}+{0}")
        self.window.resizable(False, False)

        main_frame = Frame(self.window)
        main_frame.grid(column=0, row=0, sticky="nswe")

        right_frame = Frame(main_frame)
        right_frame.grid(column=1, row=0, sticky="nswe")

        left_frame = Frame(main_frame)
        left_frame.grid(column=0, row=0, sticky="nswe")

        left_frame_top = Frame(left_frame)
        left_frame_top.grid(column=0, row=0, sticky="nswe")

        left_frame_bot = Frame(left_frame)
        left_frame_bot.grid(column=0, row=1, sticky="nswe")

        search_button = Button(left_frame_top, height=1, width=10, text="Search", command=self.find_text)
        search_button.grid(row=0, column=0)

        self.search_field = Entry(left_frame_top)
        self.search_field.grid(row=0, column=1, sticky="nswe")

        next_button = Button(left_frame_top, height=1, width=5, text="Next", command=self.find_next)
        next_button.grid(row=0, column=2)

        prev_button = Button(left_frame_top, height=1, width=5, text="Prev", command=self.find_prev)
        prev_button.grid(row=0, column=3)

        self.matches_label = Label(left_frame_top)
        self.matches_label.grid(row=0, column=4)

        self.interview_text = Text(left_frame_bot, wrap=WORD, width=int(screen_width / 20),
                                   height=int(screen_height / 22))
        self.interview_text.insert(INSERT, interview_text)
        self.interview_text.grid(row=0, column=0, sticky="nswe")

        output_text = Text(right_frame, width=int(screen_width / 23), height=int(screen_height / 27))
        output_text.grid(row=0, column=0)

        input_text = Text(right_frame, width=int(screen_width / 23), height=int(screen_height / 135),
                          background="light blue")
        input_text.grid(row=1, column=0)

        self.button_pressed = StringVar()
        confirm_button = Button(right_frame, height=2, width=20, text="Confirm",
                                command=lambda: self.button_pressed.set(str(1)))
        confirm_button.grid(row=2, column=0, sticky="nswe")

        self.window.bind('<Return>', self.take_input())

        t1 = Thread(target=geolocate, daemon=True,
                    args=(key, output_text, input_text, confirm_button, self.button_pressed))
        t1.start()

    def run_mainloop(self):
        self.window.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.window.mainloop()
    def take_input(self):
        self.button_pressed.set(str(1))

    def on_closing(self):
        self.button_pressed.set(str(-1))
        self.window.destroy()

# Lets the user search for test in the transcript
# Main use is for searching for a location in the transcript to see which option should be added (if any)
    def find_text(self):
        text = self.search_field.get()
        start = '1.0'
        self.matches = 0
        self.counter = 1
        if text:
            self.clear_tags()
            while 1:
                start = self.interview_text.search(text, start, regexp=True, nocase=True, stopindex=END)
                if not start: break
                last = '%s+%dc' % (start, len(text))
                self.interview_text.tag_add('found', start, last)
                self.found_words.append((start, last))
                self.matches += 1
                start = last
                self.interview_text.tag_config('found', background='light blue')
                self.interview_text.tag_config('next', background='dodger blue')
        if self.matches == 0:
            self.matches_label.config(text="No matches found")
        else:
            self.matches_label.config(text=f"1 of {str(self.matches)}")
            self.interview_text.tag_remove('found', self.found_words[0][0], self.found_words[0][1])
            self.interview_text.tag_add('next', self.found_words[0][0], self.found_words[0][1])
            self.interview_text.see(self.found_words[0][0])

    def find_next(self):
        if self.matches != 0:
            self.add_found_tags()
            if self.counter == len(self.found_words):
                self.counter = 1
            else:
                self.counter += 1
            self.add_next_tags()
            self.matches_label.config(text=f"{self.counter} of {str(self.matches)}")
            self.interview_text.see(self.found_words[self.counter - 1][0])

    def find_prev(self):
        if self.matches != 0:
            self.add_found_tags()
            if self.counter == 1:
                self.counter = len(self.found_words)
            else:
                self.counter -= 1
            self.add_next_tags()
            self.matches_label.config(text=f"{self.counter} of {str(self.matches)}")
            self.interview_text.see(self.found_words[self.counter - 1][0])

    def add_found_tags(self):
        self.interview_text.tag_remove('next', self.found_words[self.counter - 1][0],
                                       self.found_words[self.counter - 1][1])
        self.interview_text.tag_add('found', self.found_words[self.counter - 1][0],
                                    self.found_words[self.counter - 1][1])

    def add_next_tags(self):
        self.interview_text.tag_remove('found', self.found_words[self.counter - 1][0],
                                       self.found_words[self.counter - 1][1])
        self.interview_text.tag_add('next', self.found_words[self.counter - 1][0],
                                    self.found_words[self.counter - 1][1])

    def clear_tags(self):
        for tag in self.found_words:
            self.interview_text.tag_remove("found", tag[0], tag[1])
            self.interview_text.tag_remove("next", tag[0], tag[1])
        self.found_words.clear()

# Once the user/NER chooses location name, GEOpy then finds the geographical coordinates for those locations
# Need the coordinates because that is how the mapping module on Omeka gets the locations
def geolocate(geo, output, input_text, confirm_button, button_pressed):
    locations_set = set([])
    address_set = set( [])
    lat_long_str = ""
    # Bounding box is set for around the Gulf South
    # Importance level is based on the visits to the place's Wikipedia page, options are sorted by their importance
    # If the most important option for each place name is either outside the bounding box or below the benchmark,
    # The user is asked to make the decision for what should be added
    bounding_box = [34, -102, 25, -80]
    importance_benchmark = .5

    print(interview_locations)

    gainesville = False

    for row in interview_locations:
        if row not in locations_set:
            location = row
            # Basically every interview starts with gainesville because UF address
            # This is basically just to skip the first reference to Gainesville, if it shows up later it will be added
            if location == "Gainesville" and not gainesville:
                gainesville = True
                continue
            locations_set.add(location)
        else:
            continue
        try:
            address = geo(query=location, exactly_one=False, limit=5, addressdetails=True, country_codes='US', featuretype='settlement')
        except (GeocoderTimedOut, GeocoderServiceError, GeocoderUnavailable) as e:
            print(f"Geocoding failed for {location}: {e}")
            continue

        # Skips address if:
            # Empty
            # A state (Not very helpful to add 'Florida' or 'Georgia' to the locations)
            # If the address has been seen already
            # if the importance is too low (this number can be changed above if the number is too strict)
        if not address:
            continue
        if address[0].raw['addresstype'] == "state":
            continue
        if str(address[0].raw['lat']) + '/' + str(address[0].raw['lon']) in address_set:
            continue
        address_set.add(str(address[0].raw['lat']) + '/' + str(address[0].raw['lon']))
        if float(address[0].raw['importance']) < importance_benchmark:
            continue

        # If location is in the gulf south, add it without asking for input
        if check_bounds(bounding_box, float(address[0].raw['lat']), float(address[0].raw['lon'])):
            lat_long_str = add_location(str(address[0].raw['lat']), str(address[0].raw['lon']), lat_long_str)
            output.insert(END, "\nLocation Found: " + address[0].raw['display_name'] + "\n")
            output.see("end")
            continue

        # If location is not in gulf south, look for user confirmation
        output.insert(END, "\nFor " + location + ", which location is best?" + "\n")
        output.insert(END, str(0) + ": " + "Do not include location" + "\n")
        for i in range(len(address)):
            output.insert(END, str(i + 1) + ": " + address[i].raw['display_name'] + "\n")
        output.insert(END, "Please choose an option: " + "\n")
        output.see("end")

        # Waiting for user input loop
        while True:
            confirm_button.wait_variable(button_pressed)
            if button_pressed.get() == "-1":
                exit()
            confirmation = input_text.get("1.0", END)
            input_text.delete('1.0', END)
            if confirmation == "":
                continue
            try:
                confirmation = int(confirmation)
                if confirmation < 0 or confirmation > len(address):
                    raise ValueError
                if confirmation == 0:
                    output.insert(END, "Location ignored" + "\n")
                else:
                    output.insert(END, f"Location {confirmation} added" + "\n")
                    lat_long_str = add_location(str(address[confirmation - 1].raw['lat']),
                                                str(address[confirmation - 1].raw['lon']),
                                                lat_long_str)
                break

            except ValueError:
                output.insert(END, "Please choose a valid option" + "\n")

            output.see("end")

    # Once the location list is empty, add the locations to the dictionary that is used to build the CSV
    output.insert(END, "\nLocations Added! Please check the output file")
    output.see("end")
    lat_long_str = lat_long_str[:-1]
    values_dict = {'Latitude/Longitude': lat_long_str}
    get_interview_field_values(values_dict)

# Read the interview file to show it on the right side of the window
def get_text():
    txt = ""
    for filename in os.listdir("Input"):
        if filename.endswith(".txt"):
            filepath = os.path.join("Input", filename)
            with open(filepath, "r", encoding="utf-8") as f:
                txt += f.read()
    return txt

# NER that pulls locations names(not adresses) out of the interview transcript
def get_locations(txt):
    doc = nlp(txt)
    return [ent.text for ent in doc.ents if ent.label_ in ("GPE", "LOC")]

def check_bounds(bounds, lat, lon):
    if bounds[0] > lat > bounds[2]:
        if lon < 0:
            if bounds[1] < lon < bounds[3]:
                return True
    return False

def add_location(address_lat, address_lon, latlong_str):
    latlong_str += address_lat + '/' + address_lon
    latlong_str += ";"
    return latlong_str

# Gets the pertinent information from the transcript and locations dict
# Is reliant on the format of the interview, if the format is different from the norm(usually non-finished transcripts),
# when adding to Omeka some fields will be blank / filled with wrong information
def get_interview_field_values(values_dict):
    title = False
    filelist = glob.glob("Input\\*.txt")
    for file in filelist:
        reading = open(file, 'r', encoding='utf-8')
        while True:
            content = reading.readline()
            if not content:
                break
            if not content.strip():
                continue
            match content.split()[0].strip():
                case "AAHP":
                    title_name = "AAHP "
                    if not title:
                        values_dict['Title'] = title_name + content.strip("African American History Project" "()" "\n")
                        title = True
                case "MFP":
                    if not title:
                        values_dict['Title'] = content.strip()
                        title = True
                case "Abstract:":
                    abstract = ""
                    while True:
                        print(content.strip())
                        if not content.strip():
                            content = reading.readline()
                            continue
                        if content.split()[0].strip("[") == "Keywords:":
                            keywords = ""
                            for word in content.strip("[Keywords:").replace(',', ';').split(";"):
                                keywords += word.strip("[ ]\n")
                                keywords += ";"
                            keywords = keywords.strip(";")
                            values_dict['Table of Contents'] = keywords.strip()
                            break
                        elif content.split()[0].strip("[") == "Keywords":
                            keywords = ""
                            for word in content.strip("Keywords").replace(',', ';').split(";"):
                                keywords += word.strip("[ ]\n")
                                keywords += ";"
                            keywords = keywords.strip(";")
                            values_dict['Table of Contents'] = keywords.strip()
                            break
                        abstract += content.strip("Abstract: \n")
                        content = reading.readline()
                    values_dict['Description'] = abstract
                case "Interviewee:":
                    interviewer = ""
                    date = ""
                    for word in content.split(":"):
                        if word.strip()[-4:] == "Date":
                            interviewer = word.strip("Date")
                        date = word.strip("\n")
                    values_dict['interviewer'] = interviewer
                    values_dict['Date'] = date
                    break
                case "Interviewer:":
                    interviewer = ""
                    date = ""
                    for word in content.split(":"):
                        if word.strip()[-11:] == "Interviewee":
                            interviewer = word.strip("Interviewee")
                        date = word.strip("\n")
                    values_dict['interviewer'] = interviewer
                    values_dict['Date'] = date
                    break
        write_to_CSV(values_dict)

# Writes the dict values to the csv for the CSV import module to read
def write_to_CSV(values_dict):
    fields = ["Title", "Description", "Table of Contents", "interviewer", "Date", "Latitude/Longitude"]

    with open("Output/location_output.csv", 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fields)
        writer.writeheader()
        writer.writerow(values_dict)


if __name__ == '__main__':
    geolocator = Nominatim(user_agent="AAHP (tj.moore@ufl.edu)")
    # min_delay is for API call limit
    geocode = RateLimiter(geolocator.geocode, min_delay_seconds=1)
    interview_text = get_text()
    interview_locations = get_locations(interview_text)

    main_window = Window(geocode)
    main_window.run_mainloop()
