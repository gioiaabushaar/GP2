/* "checkproc" — internal helper, shipped SUID-root.
   Flaw: calls an external command by name (no absolute path) after raising privileges. */
#include <stdlib.h>
#include <unistd.h>
int main(void) {
    setuid(0);
    setgid(0);
    system("ps -ef");   /* resolved via PATH -> hijackable */
    return 0;
}
