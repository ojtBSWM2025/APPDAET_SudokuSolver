
import customtkinter as ctk #need this for the fonts (normal font + bold font for the clues)
from SudokuSolverUI import SudokuSolver
from SudokuProblems import PROBLEMS
import copy
import random
import threading #lets the solver run in the background so the window doesnt freeze
import time #for the time limit (so the solver can give up instead of running forever)
import sys #to let the window n the solver take turns more often (see startSolving)

class SudokuSolverClass(SudokuSolver):
    def __init__(self):
            super().__init__()
            self.currentIndex = None #no puzzle loaded yet (stops Reset from crashing before a puzzle is picked)

            #solving happens in the background (on another thread) so the window never freezes
            self.solving = False #True while the background solver is busy
            self.stopSolving = False #Backtrack checks this, if it turns True it gives up straight away
            self.solveTimeLimit = 15 #seconds, after this the solver gives up (so no more freezing/deadlocks)

            #colours n stuff so u can tell whose number is whose
            self.clueColor = "#111111" #clues (the numbers that came with the puzzle) are black
            self.clueBackground = "#e9e9e9" #and the clue squares are grey so they stand out
            self.userColor = "#1d4ed8" #numbers YOU type are blue
            self.computerColor = "#15803d" #numbers the computer puts in (hint/see solution) are green
            self.wrongColor = "#dc2626" #after u press Solve, ur wrong numbers turn red
            self.normalBackground = "#ffffff" #every other square is just white
            self.normalFont = ctk.CTkFont(family="Consolas", size=22) #normal font for the squares (same as the UI)
            self.boldFont = ctk.CTkFont(family="Consolas", size=22, weight="bold") #bold font, only for the clues

            #kinds remembers WHO put the number in each square: "clue", "user" or "computer"
            #its a 9x9 list just like the board, so kinds[row][col] goes with board[row][col]
            #theres no puzzle at the start so every square is "user" (urs to type in)
            self.kinds = self.makeKinds("user")

            #number picker = the 1-9 row under the board
            #u click a square, n the numbers that cant go there get crossed out (same Candidates list Backtrack uses)
            self.pickedSquare = None #the square u clicked on last, like (row, col). None = u havent clicked one yet
            self.pickedBackground = "#dbeafe" #light blue, so u can see which square the picker is for
            self.pickerFont = ctk.CTkFont(family="Consolas", size=20) #numbers that CAN go in the square
            self.crossedFont = ctk.CTkFont(family="Consolas", size=20, overstrike=True) #overstrike = crossed out, for numbers that CANT go there
            for num in range(1, 10):
                button = getattr(self, f"numberPickerButton{num}") #numberPickerButton1 to numberPickerButton9
                button.configure(command=lambda n=num: self.onNumberPicked(n)) #puts that number in the picked square
                #how a crossed out number looks (disabled = cant be clicked): white with light grey text n border
                button.configure(fg_color_disabled="#ffffff", text_color_disabled="#b5b5b5", border_color_disabled="#dddddd")

            #clash marks: when u press the lightbulb n some numbers clash, those squares turn light red
            self.clashSquares = [] #the squares the lightbulb marked, like [(0, 3), (0, 7)]. empty = nothing marked
            self.clashBackground = "#fecaca" #light red
            self.clashMessage = "The red squares clash. Fix them first."
            self.labelBeforeClash = None #what the score text said before the clash message, so we can put it back once theyre fixed

            #make ur own puzzle: on a clean slate (no puzzle on the board) u type ur own puzzle n press See Solution
            self.ownPuzzle = None #ur own puzzle's clues once See Solution solved it (None = u havent made one)
            self.invalidMessage = "Invalid puzzle: the red squares clash." #only for ur OWN puzzle (the 50 never clash)
            self.makeOwnButton.configure(command=self.onMakeOwnClicked)
            #how it looks greyed out (a puzzle is on the board): white with light grey text n border, same as a crossed out 1-9 number
            self.makeOwnButton.configure(fg_color_disabled="#ffffff", text_color_disabled="#b5b5b5", border_color_disabled="#dddddd")

            self.solveBoardButton.configure(command=self.onSolveClicked)
            #Solve is black n CTkMaker's hover can only make colours darker (black cant get any darker),
            #so we make it go dark grey when ur mouse is on it here instead (same grey as the black 1-9 picker button)
            self.solveBoardButton.configure(hover_color="#333333")
            for number in range(1, 51):
                button = getattr(self, f"puzzleButton{number:02d}") #the "Upload board" button on each card in the drawer
                button.configure(command=lambda n=number: self.onUploadClicked(n)) #loads that puzzle, then closes the drawer

            self.resetBoardButton.configure(command=self.onResetClicked)
            self.clearBoardButton.configure(command=self.onClearClicked)
            self.randomizeBoardButton.configure(command=self.onRandomizeClicked) #loads a random puzzle out of the 50

            #burger menu: drawer starts closed, the menu button opens/closes it
            self.drawerOpen = True
            self.closeDrawer()
            self.menuButton.configure(command=self.toggleDrawer)

            #undo / redo: history = older boards, future = boards you undid (for redo)
            #each thing we save is [board, kinds] so undo brings back the colours too, not just the numbers
            self.history = []
            self.future = []
            self.lastBoard = self.readBoard()
            self.lastKinds = copy.deepcopy(self.kinds) #deepcopy so this one doesnt change when self.kinds changes
            for row in range(9):
                for col in range(9):
                    square = getattr(self, f"boardCellR{row}C{col}")
                    square.bind("<Key>", lambda event, r=row, c=col: self.stopTypingOnClue(event, r, c)) #clues are locked, ts stops u typing/deleting in them
                    square.bind("<KeyRelease>", lambda event, r=row, c=col: self.onSquareTyped(r, c)) #every time you type, colour it blue + remember it for undo
                    square.bind("<FocusIn>", lambda event, r=row, c=col: self.onSquarePicked(r, c)) #clicking (or tabbing into) a square picks it for the number picker
                    self.styleSquare(row, col) #gives every square its starting look (white square, blue text)
            self.undoButton.configure(command=self.onUndoClicked)
            self.redoButton.configure(command=self.onRedoClicked)

            #lightbulb: fills one correct empty square
            self.hintButton.configure(command=self.onHintClicked)

            #see solution: fills in the whole answer (Solve only gives u a score now)
            self.seeSolutionButton.configure(command=self.onSeeSolutionClicked)

            #no square is picked yet, so this shows the little "Click a square" message instead of the 1-9 row
            self.updatePicker()
            self.updateMakeOwnButton() #the board starts empty (clean slate), so Make Your Own can be used
    def setStatus(self, title, detailed, type): #fixes the statust
                color = "#e6edf3" #defailt
                    
                if type == 1: #informative
                    color = "#288efa"
                elif type == 2: #success!
                    color = "#20d63e"
                elif type == 3: #ERROR
                    color = "#fa4e4e"
                #the new UI only has one text label (scoreLabel), so the message goes there; "detailed" is unused for now
                self.scoreLabel.configure(text=title, text_color=color)

    def onSolveClicked(self): #Solve = checks UR answers n gives a score out of 81 (it doesnt fill anything in)
        if self.puzzleIsOnScreen() == False: #no puzzle = nothing to compare ur answers to
            self.setStatus("Load a puzzle first to get a score.", "", 1)
            return
        puzzle = self.originalPuzzle() #the ORIGINAL puzzle, so ur numbers cant mess up the right answers
        self.startSolving(puzzle, self.showScore) #works out the right answers in the background, then calls showScore

    def showScore(self, solution): #gets called with the solved puzzle once the background solver is done
        if solution is None: #shouldnt happen for the 50 puzzles but js in case
            self.setStatus("Couldn't work out the answers.", "", 3)
            return

        board = self.readBoard() #whats on the screen right now
        score = 0
        for row in range(9):
            for col in range(9):
                if board[row][col] == solution[row][col]: #right number (clues count too) = +1
                    score = score + 1
                elif board[row][col] != 0: #theres a number but its wrong, so make it red
                    self.kinds[row][col] = "wrong"
                    self.styleSquare(row, col)
                #empty squares (0) dont count n dont change colour

        self.recordChange() #so Undo can take the red away again

        if score == 81: #every single square is right
            self.scoreLabel.configure(text="Score: 81 / 81  Solved!", text_color=self.computerColor) #green = u did it
        else:
            self.scoreLabel.configure(text=f"Score: {score} / 81", text_color="#111111") #normal black

    
        
    def readBoard(self): #this reads the board
            board = []
            for row in range(9): #in range 9, because theres 9 rows, so we start working with whats in the rows
                rowList = []
                for col in range(9): #in range 9, as theres 9 columns, so per row, whats in each column?
                    name = f"boardCellR{row}C{col}" #this calls the widget (with format of boardCellR(Row)C(Column)) box, allowing us to view whats in it
                    widget = getattr(self, name) #this allows us to get the value of said widget
                    value = widget.get() #same here, gets the value
                    if value.isdigit(): #if its a digit, it will append to our current list we're making
                        rowList.append(int(value)) 
                    else:
                        rowList.append(0) #if nothings in it, it defaults to zero
                board.append(rowList) #this just appends the current row

            """ Please note this is for UI backend purposes, pls ignore (dis for u LJ)
            Example of what it does, essentially gives us the board @ hand:
            
            [5, 0, 0, 0, 0, 0, 0, 0, 0]
            [0, 0, 5, 0, 0, 0, 0, 0, 3]
            [0, 0, 0, 0, 0, 0, 0, 0, 0]
            [0, 0, 0, 0, 0, 0, 0, 0, 0]
            [0, 0, 0, 0, 5, 0, 0, 3, 0]
            [4, 0, 0, 0, 0, 0, 0, 0, 0]
            [0, 0, 0, 0, 0, 0, 0, 0, 0]
            [0, 0, 0, 0, 0, 0, 0, 0, 0]
            [0, 0, 0, 0, 0, 0, 0, 2, 0]
            """
            return board



    def GenerateBoard(self, index): #generate UI of board based on the current puzzle when clicked on a puzzle button
        #Output to the UI board the current board (self.board)
        self.currentIndex = index
        if index is None: #None = ur OWN puzzle (Make Your Own), not one of the 50
            self.board = copy.deepcopy(self.ownPuzzle)
        else:
            self.ownPuzzle = None #one of the 50 is loaded, so ur own puzzle is gone
            self.board = copy.deepcopy(PROBLEMS[index - 1]) #this allows us to copy the current puzzle into the board, so we can work with it without changing the original puzzle
        self.pickedSquare = None #new puzzle, so no square is picked for the 1-9 picker yet
        self.clashSquares = [] #n no squares are marked as clashing either
        self.focus_set() #takes the typing cursor out of the board too, so clicking any square picks it again

        for row in range(9):
            for col in range(9):
                name = f"boardCellR{row}C{col}" #this calls the widget (with format of boardCellR(Row)C(Column)) box, allowing us to view whats in it
                widget = getattr(self, name) #this allows us to get the value of said widget
                widget.delete(0, "end") #this clears the current value in the widget
                if self.board[row][col] != 0: #if the current square is not empty, it will insert the value into the widget
                    widget.insert(0, str(self.board[row][col]))
                    self.kinds[row][col] = "clue" #came with the puzzle so its a clue (grey, bold n locked)
                else:
                    self.kinds[row][col] = "user" #empty square, ts urs to fill in
                self.styleSquare(row, col) #colours the square depending on its kind (also gets rid of leftover green from a solve/hint)

        #a new puzzle starts with a fresh undo/redo history
        self.history = []
        self.future = []
        self.lastBoard = self.readBoard()
        self.lastKinds = copy.deepcopy(self.kinds)

        #new puzzle = fresh start, so put the score text back how it was at the start
        #(gets rid of old messages like "Invalid puzzle: the red squares clash." from the last puzzle)
        self.scoreLabel.configure(text="Score: 0 / 81", text_color="#111111") #same text + black colour as in SudokuSolverUI.py
        self.updatePicker() #new numbers on the board, so the crossed out ones change too
        self.updateMakeOwnButton() #a puzzle is on the board now, so Make Your Own gets greyed out

        #button to relate to the puzzle
        
        
    

    def LocationValidator(self, board, row, col, num):
        #note that board allows us to traverse, so think of editting via 2d array

        #check if valid in row
        for c in range(9): 
            if c == col:
                continue #skip if its our square

            if board[row][c] == num: #checks if a number is already in the row, if it is, it returns false
                return False
                  
        #check if valid in column
        for r in range(9):
            if r == row:
                continue #skip if its our square
            if board[r][col] == num: #checks if a number is already in the column, if it is, it returns false
                return False
                  
        #check if valid in 3x3 square
        currentRow = (row//3) * 3 #row // 3 gives row divided by 3 without remainder, then multiplies 3 gives starting row of the 3x3 square
        currentCol = (col//3) * 3 #column // 3 gives column divided by 3 without remainder, then multiplies 3 gives starting row of the 3x3 square
        for r in range(currentRow, currentRow+3): #add +3 to the current row and column to get the end of the 3x3 square
            for c in range(currentCol, currentCol+3): 
                if r == row and c == col:
                    continue #skip if its our square

                if board[r][c] == num: #checks if a number is already in the 3x3 square generated, if it is, it returns false
                    return False

        return True #otherwise, it returns true, meaning the number is valid in that location

    def CurrentSquare(self, board):
        #this one goes thru the board ONCE n makes a list of every empty square, in reading order
        #that list is the route Backtrack follows, so "where we are" is js a spot in the list (no more looping every time)
        emptySquares = []
        for row in range(9):
            for col in range(9):
                if board[row][col] == 0: #if square is empty, it goes on the list
                    emptySquares.append((row, col))
        return emptySquares #empty list = nothing left to fill, so traversal is done



    def Candidates(self, board, row, col): #candidate checking: makes the list of numbers that can still go in this square
        #starts with 1-9 n crosses out every number thats already in the square's row, column or 3x3 box
        options = []
        for num in range(1, 10): #goes thru 1-9
            if self.LocationValidator(board, row, col, num): #not in its row, column or 3x3 box already, so it doesnt get crossed out
                options.append(num)
        return options #whats left = the only numbers that can go here (empty list = nothing fits, so a number before this is wrong)

    def EverySquareHasCandidates(self, board, emptySquares): #candidate checking BEFORE backtracking starts
        #if any empty square already has all 9 numbers crossed out, the board can never be solved,
        #so we can say "no solution" straight away instead of backtracking for ages (or until the 15 second limit)
        for square in emptySquares:
            if len(self.Candidates(board, square[0], square[1])) == 0: #nothing left on its list
                return False
        return True

    def Backtrack(self, board, emptySquares, i):
        #this easily just combines location validator and current square
        #emptySquares = the list from CurrentSquare, i = which empty square on the list we're filling rn (0 = the first one)

        if self.stopSolving == True: #took too long (checkSolving sets this) so give up, ts is what stops it freezing forever
            return False

        if i == len(emptySquares): #went past the last empty square, so every square has a number = the board is solved
            return True
        row, col = emptySquares[i] #the square to work on, straight from the list (no for loop!!)

        options = self.Candidates(board, row, col) #the list of numbers that can go in this square (the rest got crossed out)
        for num in options: #tries each number left on the list, one at a time
            board[row][col] = num #this is so the next call sees it, when the next call's Candidates looks @ row/column/box the num is placed in
            if self.Backtrack(board, emptySquares, i + 1): #redoes it recursively for the NEXT empty square on the list
                return True #if it can be solved, it returns true
            board[row][col] = 0 #essentially undoes it if it didnt work out so it tries the next number on the list, the most IMPORTANT part

        return False #this returns false if it ccannot be solved (every number on the list hit a dead end, or the list was empty)
    
    """ are you catching my drift? - AZ
    
    CurrentSquare - finds next empty square so it can work on that
    LocattionValidator - checks if number is valid in that square in three parameters (row, column, 3x3)

    backtrack - connects everything together, recursively solves the board by checking if a number is valid in the current square, and if it is, it places it there and calls itself again to check the next square. If it cannot be solved, it backtracks and tries the next number.
    
    """

    

    
    
            
    def ProblemClicked(self):
        #this is the function that is called when a puzzle button is clicked, it will generate the board based on the puzzle number
        button = self.focus_get() #this gets the button that was clicked
        if button is not None: #if a button was clicked
            index = int(button.cget("text")) #this gets the text of the button, which is the puzzle number
            

    def onResetClicked(self): #if reset is clicked, then it js resets back to the problem set from earlier
        if self.ownPuzzle is not None: #ur own puzzle (Make Your Own): puts ur own clues back
            self.GenerateBoard(None)
        elif self.currentIndex is not None:
            self.GenerateBoard(self.currentIndex)
            

    def onClearClicked(self): #clear js removes everything, basic shit
        for row in range(9):
            for col in range(9):
                square = getattr(self, f"boardCellR{row}C{col}")
                square.delete(0, "end")
                self.kinds[row][col] = "user" #clear removes the clues too, so the whole board is urs now (nothing locked)
                self.styleSquare(row, col)
        self.recordChange() #so Undo can bring the board back (clues n all)

    # ---------------- telling the clues and ur numbers apart ----------------

    def makeKinds(self, kind): #makes a 9x9 list where every square is the same kind (like "user")
        kinds = []
        for row in range(9): #same idea as readBoard, 9 rows
            rowList = []
            for col in range(9): #9 squares per row
                rowList.append(kind)
            kinds.append(rowList)
        return kinds

    def styleSquare(self, row, col): #colours ONE square depending on who put the number there
        square = getattr(self, f"boardCellR{row}C{col}") #gets the square widget
        kind = self.kinds[row][col] #who put the number there

        background = self.normalBackground #white normally
        if self.pickedSquare == (row, col): #the square the 1-9 picker is for
            background = self.pickedBackground #light blue so u can see which one it is
        if (row, col) in self.clashSquares: #the lightbulb found out this number clashes with another one
            background = self.clashBackground #light red (beats light blue so u dont miss it)

        if kind == "clue": #came with the puzzle: grey square, bold black number
            square.configure(fg_color=self.clueBackground, text_color=self.clueColor, font=self.boldFont)
        elif kind == "computer": #hint or see solution put it there: white square, green number
            square.configure(fg_color=background, text_color=self.computerColor, font=self.normalFont)
        elif kind == "wrong": #Solve found out its wrong: white square, red number
            square.configure(fg_color=background, text_color=self.wrongColor, font=self.normalFont)
        else: #"user" = u typed it (or its empty n waiting for u): white square, blue number
            square.configure(fg_color=background, text_color=self.userColor, font=self.normalFont)

    def onSquareTyped(self, row, col): #runs every time u let go of a key inside a square
        if self.kinds[row][col] == "clue": #clues are locked so nothing changed, js ignore it
            return

        text = getattr(self, f"boardCellR{row}C{col}").get() #whats in the square right now
        if text.isdigit(): #same as readBoard, digits become numbers
            newValue = int(text)
        else:
            newValue = 0 #empty or letters count as 0

        if newValue != self.lastBoard[row][col]: #only if the number actually changed (arrow keys n tab dont count)
            self.kinds[row][col] = "user" #u typed it so its urs now (blue), even if a hint was there before
            self.styleSquare(row, col)

        self.recordChange() #remember it so undo works

    def stopTypingOnClue(self, event, row, col): #clues are locked, ts blocks typing n deleting in them
        if self.kinds[row][col] != "clue": #not a clue so let the key through like normal
            return

        #these keys only move around, they dont change the number so theyre allowed
        allowedKeys = ["Tab", "ISO_Left_Tab", "Left", "Right", "Up", "Down", "Home", "End", "Shift_L", "Shift_R"]
        if event.keysym in allowedKeys:
            return

        return "break" #"break" tells tkinter to stop right here, so the key never reaches the square

    # ---------------- burger menu (drawer with the 50 puzzles) ----------------

    def openDrawer(self):
        self.puzzleDrawer.place(x=0, y=0)
        self.puzzleDrawerList.place(x=12, y=66)
        self.menuButton.lift() #keep the burger on top so it can close the drawer again
        self.drawerOpen = True

    def closeDrawer(self):
        self.puzzleDrawer.place_forget()
        self.puzzleDrawerList.place_forget()
        self.drawerOpen = False

    def toggleDrawer(self):
        if self.drawerOpen:
            self.closeDrawer()
        else:
            self.openDrawer()

    def onUploadClicked(self, number): #"Upload board" on a card: load that puzzle, then close the drawer
        self.GenerateBoard(number)
        self.closeDrawer()

    def onRandomizeClicked(self): #loads a random puzzle out of the 50 (never the same one twice in a row)
        choices = []
        for number in range(1, len(PROBLEMS) + 1): #puzzle numbers 1 to 50
            if number != self.currentIndex: #skip the puzzle that is already on screen
                choices.append(number)
        self.GenerateBoard(random.choice(choices)) #random.choice picks one item from the list
        self.closeDrawer() #if the drawer was open, close it so you can see the new puzzle

    # ---------------- undo / redo ----------------

    def writeBoard(self, board): #puts a whole board (9 lists of 9 numbers) on the screen
        #NOTE: set self.kinds BEFORE calling this, it uses kinds to pick the colours
        for row in range(9):
            for col in range(9):
                square = getattr(self, f"boardCellR{row}C{col}")
                square.delete(0, "end")
                if board[row][col] != 0:
                    square.insert(0, str(board[row][col]))
                self.styleSquare(row, col) #clue = grey n bold, urs = blue, computer = green
        self.updateClashes() #undo/redo might have fixed a clash, so take the light red off those
        self.updatePicker() #undo/redo changed the board, so the crossed out numbers might be different now
        self.updateMakeOwnButton() #undo/redo might have brought the clues back (or taken them away)

    def recordChange(self, event=None): #remembers the board (n who put each number there) before each change
        newBoard = self.readBoard()
        if newBoard != self.lastBoard or self.kinds != self.lastKinds: #only if something actually changed
            self.history.append([self.lastBoard, self.lastKinds]) #saves the old board AND the old kinds together
            self.future = [] #a new change means there is nothing left to redo
            self.lastBoard = newBoard
            self.lastKinds = copy.deepcopy(self.kinds) #deepcopy so changing self.kinds later doesnt change this too
        self.updateClashes() #if u fixed a clashing number, it goes back to its normal colour
        self.updatePicker() #the board changed, so the crossed out numbers might be different now
        self.updateMakeOwnButton() #Clear takes the clues away, so Make Your Own can be used again

    def onUndoClicked(self):
        if len(self.history) == 0: #nothing to undo
            return
        self.future.append([self.lastBoard, self.lastKinds]) #save where we are now so redo can come back here
        old = self.history.pop() #old is [board, kinds]
        self.lastBoard = old[0]
        self.lastKinds = old[1]
        self.kinds = copy.deepcopy(old[1]) #put the old kinds back FIRST so writeBoard colours everything right
        self.writeBoard(self.lastBoard)

    def onRedoClicked(self):
        if len(self.future) == 0: #nothing to redo
            return
        self.history.append([self.lastBoard, self.lastKinds]) #save where we are now so undo can come back here
        new = self.future.pop() #new is [board, kinds]
        self.lastBoard = new[0]
        self.lastKinds = new[1]
        self.kinds = copy.deepcopy(new[1]) #same as undo, kinds first then write the board
        self.writeBoard(self.lastBoard)

    # ---------------- lightbulb hint ----------------

    def onHintClicked(self): #fills the first empty square with its correct number (or shows u which numbers clash)
        board = self.readBoard()
        clashes = self.FindClashes(board) #every square whose number is already in its row, column or 3x3 box
        if len(clashes) > 0: #a board with clashing numbers can't be solved, so show WHERE they are instead of a hint
            self.showClashes(clashes, self.clashMessage)
            return

        emptySquares = self.CurrentSquare(board) #CurrentSquare gives a LIST now, not one square
        if len(emptySquares) == 0: #empty list = no empty squares
            self.setStatus("No empty squares left.", "", 1)
            return

        if self.puzzleIsOnScreen(): #a puzzle is on screen: solve the ORIGINAL puzzle, so the hint is right even if ur entries are wrong
            target = self.originalPuzzle()
        else: #ur own board: solve what is on screen
            target = board
        self.startSolving(target, self.showHint) #solves in the background, then calls showHint

    def showHint(self, solution): #gets called with the solved board once the background solver is done
        if solution is None: #no solution = something on the board is wrong
            self.setStatus("Mistake spotted!", "", 3)
            return

        emptySquares = self.CurrentSquare(self.readBoard())
        if len(emptySquares) == 0: #got filled in while we were solving, nothing to do
            return
        row, col = emptySquares[0] #the FIRST empty square gets the hint
        square = getattr(self, f"boardCellR{row}C{col}")
        square.delete(0, "end")
        square.insert(0, str(solution[row][col]))
        self.kinds[row][col] = "computer" #green = the computer put it there, not u
        self.styleSquare(row, col)
        self.recordChange() #so Undo can take the hint back

    def FindClashes(self, board): #makes a list of every square whose number is ALREADY somewhere else in its row, column or 3x3 box
        clashes = []
        for row in range(9):
            for col in range(9):
                if board[row][col] != 0: #only squares that have a number
                    if self.LocationValidator(board, row, col, board[row][col]) == False: #same number somewhere else in its row/column/box
                        clashes.append((row, col))
        return clashes

    def showClashes(self, clashes, message): #turns the clashing squares light red n shows the message (lightbulb or invalid puzzle)
        self.clashSquares = clashes
        for square in clashes:
            self.styleSquare(square[0], square[1]) #clues stay grey tho, a clue is always right so its never the clue's fault
        if self.scoreLabel.cget("text") not in [self.clashMessage, self.invalidMessage]: #remember what it said before (not if its already a clash message, like pressing it twice)
            self.labelBeforeClash = [self.scoreLabel.cget("text"), self.scoreLabel.cget("text_color")]
        self.setStatus(message, "", 3)

    def updateClashes(self): #runs after every change, takes the light red off the squares that dont clash anymore
        if len(self.clashSquares) == 0: #nothing is marked, so nothing to do
            return
        stillClashing = self.FindClashes(self.readBoard())
        oldClashes = self.clashSquares
        self.clashSquares = []
        for square in oldClashes:
            if square in stillClashing: #still clashes, so it stays light red
                self.clashSquares.append(square)
        for square in oldClashes:
            if square not in self.clashSquares: #fixed!! back to its normal colour
                self.styleSquare(square[0], square[1])
        if len(self.clashSquares) == 0 and self.scoreLabel.cget("text") in [self.clashMessage, self.invalidMessage]: #all fixed, so put the old text back too
            self.scoreLabel.configure(text=self.labelBeforeClash[0], text_color=self.labelBeforeClash[1])



    # ---------------- checks used before solving ----------------

    def BoardIsValid(self, board): #checks every number ALREADY on the board follows the rules (no clashes)
        #Backtrack only checks the numbers IT puts in, so we have to check the ones already there ourselves
        for row in range(9):
            for col in range(9):
                if board[row][col] != 0: #only squares that have a number
                    if self.LocationValidator(board, row, col, board[row][col]) == False: #same number somewhere else in its row/column/box
                        return False
        return True

    def puzzleIsOnScreen(self): #True if a puzzle (one of the 50, or ur own one) is on the board (Clear takes the clues away)
        for row in range(9):
            for col in range(9):
                if self.kinds[row][col] == "clue": #found a clue, so the puzzle is still there
                    return True
        return False

    def originalPuzzle(self): #the puzzle on the board the way it started (just the clues)
        if self.ownPuzzle is not None: #ur own one (Make Your Own)
            return self.ownPuzzle
        return PROBLEMS[self.currentIndex - 1] #one of the 50

    # ---------------- see solution ----------------

    def onSeeSolutionClicked(self): #See Solution = fills in the WHOLE answer using Backtrack
        board = self.readBoard()
        if self.puzzleIsOnScreen(): #a puzzle is loaded: solve the ORIGINAL puzzle (ur numbers r js answers, so they cant make it invalid)
            self.startSolving(self.originalPuzzle(), self.showSolution) #solves in the background, then calls showSolution
            return

        #clean slate = the numbers on the board r ur OWN puzzle (Make Your Own), so check its clues first
        if self.BoardIsValid(board) == False: #clues that clash = invalid puzzle, it can NEVER be solved (this used to freeze everything)
            self.showClashes(self.FindClashes(board), self.invalidMessage) #marks the clashing ones light red
            return
        self.startSolving(board, self.showOwnSolution) #solves ur puzzle in the background, then calls showOwnSolution

    def showOwnSolution(self, solution): #See Solution on ur OWN puzzle, gets called once the background solver is done
        if solution is None: #ur clues dont clash but theres still no answer
            self.setStatus("This board has no solution.", "", 3)
            return
        self.ownPuzzle = self.readBoard() #the numbers u typed r ur puzzle's clues now
        self.GenerateBoard(None) #turns them into clues (grey, bold n locked) like the 50 puzzles, so Reset brings them back
        self.showSolution(solution) #fills in the rest in green n says how long it took

    # ---------------- make your own puzzle ----------------

    def onMakeOwnClicked(self): #Make Your Own: only works on a clean slate (no puzzle on the board)
        if self.puzzleIsOnScreen(): #theres already a puzzle (one of the 50 or ur own), u cant make ur own on top of it
            return
        self.setStatus("Type a puzzle, then press See Solution.", "", 1)

    def updateMakeOwnButton(self): #Make Your Own is greyed out while a puzzle is on the board (only works on a clean slate)
        newState = "normal"
        if self.puzzleIsOnScreen():
            newState = "disabled"
        if self.makeOwnButton.cget("state") != newState: #only change it when it needs to (no flickering every time u type)
            self.makeOwnButton.configure(state=newState)

    def showSolution(self, solution): #gets called with the solved board once the background solver is done
        if solution is None: #Backtrack tried everything, theres no answer
            self.setStatus("This board has no solution.", "", 3)
            return

        board = self.readBoard()
        for row in range(9):
            for col in range(9):
                if self.kinds[row][col] == "clue": #clues are already right, leave them alone
                    continue
                if board[row][col] == solution[row][col]: #u already had this one right, so it stays urs (blue)
                    continue
                square = getattr(self, f"boardCellR{row}C{col}") #empty or wrong, so put the right number in
                square.delete(0, "end")
                square.insert(0, str(solution[row][col]))
                self.kinds[row][col] = "computer" #green = the computer put it there
                self.styleSquare(row, col)

        self.recordChange() #so Undo can take the solution away again
        #says how long Backtrack took
        milliseconds = self.solveTime * 1000 #1 second = 1000 milliseconds (ms), easier to read when its quick
        self.setStatus(f"Solved by backtracking in {milliseconds:.1f} ms.", "", 2)

    # ---------------- number picker (the 1-9 row under the board) ----------------

    def onSquarePicked(self, row, col): #runs when u click on (or tab into) a square
        oldSquare = self.pickedSquare
        self.pickedSquare = (row, col)
        if oldSquare is not None: #take the light blue off the old square
            self.styleSquare(oldSquare[0], oldSquare[1])
        self.styleSquare(row, col) #n put it on the new one
        self.updatePicker()

    def updatePicker(self): #crosses out the numbers that cant go in the picked square
        if self.pickedSquare is None: #havent clicked a square yet
            self.showPickerMessage("Click a square to see which numbers fit.")
            return
        row = self.pickedSquare[0]
        col = self.pickedSquare[1]
        if self.kinds[row][col] == "clue": #clues are locked, so theres nothing to pick
            self.showPickerMessage("Clues can't be changed, so pick another square.")
            return

        board = self.readBoard()
        options = self.Candidates(board, row, col) #the numbers that arent in the same row, column or 3x3 box
        for num in range(1, 10):
            button = getattr(self, f"numberPickerButton{num}")
            if num not in options: #already in the row, column or box: cross it out n make it unclickable
                button.configure(state="disabled", font=self.crossedFont)
            elif num == board[row][col]: #the number thats already in the square: black, so u can see whats in there
                button.configure(state="normal", font=self.pickerFont, fg_color="#111111", hover_color="#333333", text_color="#ffffff")
            else: #it fits: normal white button u can click
                button.configure(state="normal", font=self.pickerFont, fg_color="#ffffff", hover_color="#ececec", text_color="#111111")
        self.numberPickerLabel.place_forget() #hide the message...
        self.numberPicker.place(x=35, y=574) #...n show the 1-9 row (same spot as in SudokuSolverUI.py)

    def showPickerMessage(self, message): #hides the 1-9 row n shows a little message in its place
        self.numberPicker.place_forget()
        self.numberPickerLabel.configure(text=message)
        self.numberPickerLabel.place(x=35, y=574)

    def onNumberPicked(self, num): #runs when u click a number in the 1-9 row (crossed out ones cant be clicked)
        if self.pickedSquare is None: #no square picked yet
            return
        row = self.pickedSquare[0]
        col = self.pickedSquare[1]
        if self.kinds[row][col] == "clue": #clues are locked
            return
        square = getattr(self, f"boardCellR{row}C{col}")
        square.delete(0, "end")
        square.insert(0, str(num))
        self.kinds[row][col] = "user" #u picked it, so its urs (blue)
        self.styleSquare(row, col)
        self.recordChange() #so Undo works (this updates the picker too)

    # ---------------- solving in the background (so the window never freezes) ----------------

    def startSolving(self, board, whenDone): #solves a COPY of board on another thread, then calls whenDone(answer)
        if self.solving == True: #already busy, dont start a 2nd one at the same time
            self.setStatus("Still thinking...", "", 1)
            return
        self.solving = True
        self.stopSolving = False #reset it, Backtrack gives up if this turns True
        self.solveCopy = copy.deepcopy(board) #the solver works on a copy so the real board/puzzle never changes
        self.solveAnswer = None #stays None if theres no solution
        self.solveScreen = self.readBoard() #whats on screen right now, to check nothing changed while we were solving
        self.labelBefore = [self.scoreLabel.cget("text"), self.scoreLabel.cget("text_color")] #to put back after "Thinking..."
        self.whenDone = whenDone #the function to call when its done (showScore, showSolution or showHint)
        self.solveStartTime = time.time() #when we started, for the time limit
        self.saidThinking = False #so "Thinking..." only shows once

        #python only lets ONE thread run at a time n by default it only swaps every 5 ms, which let the solver hog it
        #(we measured the window going 10+ seconds without updating!), so swap way more often while solving
        self.oldSwitchInterval = sys.getswitchinterval() #remember the normal value so we can put it back after
        sys.setswitchinterval(0.0005) #0.5 ms, window stays smooth n solving is only a bit slower

        self.worker = threading.Thread(target=self.solveInBackground, daemon=True) #daemon = it stops if u close the window
        self.worker.start()
        self.after(50, self.checkSolving) #check back in 50 milliseconds

    def solveInBackground(self): #runs on the OTHER thread, so it only uses lists, NEVER the widgets (tkinter doesnt like that)
        startTime = time.time() #to time the solver (See Solution shows it)
        emptySquares = self.CurrentSquare(self.solveCopy) #the list of empty squares, made ONCE
        if self.EverySquareHasCandidates(self.solveCopy, emptySquares) == True: #quick check first: a square with NOTHING left = no solution, no need to backtrack
            if self.Backtrack(self.solveCopy, emptySquares, 0) == True: #start at the first empty square (i = 0)
                self.solveAnswer = self.solveCopy #solved! (if not, solveAnswer stays None)
        self.solveTime = time.time() - startTime #how many seconds the solver took

    def checkSolving(self): #runs every 50 ms on the main thread until the background solver is done
        timeTaken = time.time() - self.solveStartTime
        if self.worker.is_alive(): #still solving
            if timeTaken > 0.3 and self.saidThinking == False: #only say "Thinking..." if its taking a while
                self.setStatus("Thinking...", "", 1)
                self.saidThinking = True
            if timeTaken > self.solveTimeLimit: #way too long, tell Backtrack to give up (no deadlocks!)
                self.stopSolving = True
            self.after(50, self.checkSolving) #check again in 50 ms
            return

        #if we get here the background solver is done
        self.solving = False
        sys.setswitchinterval(self.oldSwitchInterval) #back to normal now that only the window is running
        if self.saidThinking == True: #take "Thinking..." away again
            self.scoreLabel.configure(text=self.labelBefore[0], text_color=self.labelBefore[1])
        if self.stopSolving == True: #it gave up because of the time limit
            self.setStatus(f"Gave up after {self.solveTimeLimit} seconds.", "", 3)
            return
        if self.readBoard() != self.solveScreen: #u changed the board while it was solving, so the answer is old now, ignore it
            return
        self.whenDone(self.solveAnswer) #give the answer (or None) to showScore / showSolution / showHint



    #ZIP BOMB!! THINK FAST CHUCKLENUTS

    """
    TODO pls work on this later
    - so tired, should be good na idk
    """



