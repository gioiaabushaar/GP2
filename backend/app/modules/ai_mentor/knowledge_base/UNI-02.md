# Basic Linux Commands

Linux files live in a directory tree. A path can be absolute from the root or relative to the current directory, and a directory name that contains a space must be quoted or escaped.

Copying leaves the original file in place and adds a second file with the same content, so two files exist afterwards. Renaming does not keep the original name: one file exists before and one file exists after, and only its name changes. Deleting removes the file, and the shell has no recycle bin.

A directory can be removed only when it is empty, unless its contents are removed with it. List a directory before and after each operation, and use manual pages to learn what a command does.

E2, E3, E4, E5 and E6 are the names of the lab's checkpoints, in order. They are not commands, files or values.
E2 checks that a file with some text exists inside the lab directory.
E3 checks that a second file has exactly the same content as the E2 file, and the original is still there.
E4 checks that the second file now has a different name and its old name is gone.
E5 checks that the original file is gone and the renamed file is still there.
E6 checks that the lab directory itself is gone while its parent directory remains.
