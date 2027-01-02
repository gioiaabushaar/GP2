# Simple Filters

A filter reads text, changes or selects part of it, and prints the result. The input file does not change. The result appears on the screen unless it is redirected into a file.

Some filters keep the first or the last lines of a file. Others keep part of every line, either by character position or by field. Fields are the parts of a line between separators, such as colons. Another filter replaces characters one by one. A filter that joins files side by side can also join two partial results.

Comparing byte by byte reports the first place where two files differ. Comparing line by line reports the lines that differ. Removing repeated lines works only on lines that are next to each other.

E1 to E9 are the names of the lab's checkpoints, in order. They are not commands, files or values.
E1 checks the two input files, which must match the given text exactly.
E2 checks two results: one keeps lines from the start of the file, and one keeps lines from its end.
E3 checks a result that keeps the same character positions of every line.
E4 checks a result built from two separate parts of every line.
E5 checks a result that keeps two fields of every line, with their separator.
E6 checks a result that keeps one field of every line.
E7 checks a new file that holds only the beginning of the first file.
E8 checks a result where the letters changed case.
E9 checks a result where one character is replaced by another. A file that does not contain the character stays the same.
