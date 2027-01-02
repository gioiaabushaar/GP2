# Linux File System

A relative path starts from the current directory, and an absolute path starts from the root. Two dots mean the parent directory. Files whose names begin with a dot are hidden from a normal listing.

Copying leaves the original in place and adds a second file. Moving takes the file away from its old place, and it can receive a new name in the same step.

An archive packs several files into one file and leaves the originals as they are. An archive is not compressed by itself. Compressing a file replaces it with a smaller file that has an extra extension, and decompressing brings the original back.

E1 to E8 are the names of the lab's checkpoints, in order. They are not commands, files or values.
E1 checks that the lab directory has two subdirectories.
E2 checks that the first subdirectory has a file with the three names.
E3 checks that both subdirectories hold the same file.
E4 checks that the file left the first subdirectory and is now in the lab directory under a new name.
E5 checks that a second file with your own text exists.
E6 checks that one archive holds exactly these two files, unchanged.
E7 checks that the compressed file took the place of the original.
E8 checks that the original is back and the compressed file is gone.
