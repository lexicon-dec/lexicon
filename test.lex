# My custom Lexicon test!
purge

create variable "score"
add "10" to "score"
remove "3" from "score"
print score

create variable "player"
add text "What is your name?" to "player"
print "Hello,"
print player

new folder"TestBox"
write "Lexicon works!" to "TestBox\note.txt"
file "TestBox\note.txt"

w/ping/google.com
