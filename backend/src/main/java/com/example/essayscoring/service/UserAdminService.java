package com.example.essayscoring.service;

import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import com.example.essayscoring.entity.Assignment;
import com.example.essayscoring.entity.EssayResult;
import com.example.essayscoring.entity.User;
import com.example.essayscoring.repository.AppealRepository;
import com.example.essayscoring.repository.AssignmentRepository;
import com.example.essayscoring.repository.EssayResultRepository;
import com.example.essayscoring.repository.TeacherRequestRepository;
import com.example.essayscoring.repository.UserRepository;

@Service
public class UserAdminService {

    private final UserRepository users;
    private final EssayResultRepository essays;
    private final AppealRepository appeals;
    private final AssignmentRepository assignments;
    private final TeacherRequestRepository teacherRequests;

    public UserAdminService(UserRepository users, EssayResultRepository essays, AppealRepository appeals,
                            AssignmentRepository assignments, TeacherRequestRepository teacherRequests) {
        this.users = users;
        this.essays = essays;
        this.appeals = appeals;
        this.assignments = assignments;
        this.teacherRequests = teacherRequests;
    }

    /** Xóa tài khoản cùng toàn bộ dữ liệu liên quan để không vi phạm khóa ngoại. */
    @Transactional
    public void deleteUser(Long id, String currentUsername) {
        User user = users.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Không tìm thấy người dùng"));
        if (user.getUsername().equals(currentUsername)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Không thể xóa chính tài khoản của mình");
        }

        // 1. Đề bài do user tạo: gỡ liên kết khỏi các bài luận rồi xóa đề bài
        List<Assignment> owned = assignments.findAllByOwnerOrderByCreatedAtDesc(user);
        for (Assignment a : owned) {
            essays.detachAssignment(a);
        }
        assignments.deleteAll(owned);

        // 2. Bỏ vai trò người chấm/duyệt của user ở các bản ghi của người khác
        appeals.clearReviewer(user);
        essays.clearReviewer(user);
        teacherRequests.clearReviewer(user);

        // 3. Khiếu nại, yêu cầu và bài luận của chính user
        appeals.deleteAllByStudent(user);
        teacherRequests.deleteAllByUser(user);
        List<EssayResult> mine = essays.findAllByOwnerOrderByCreatedAtDesc(user);
        if (!mine.isEmpty()) {
            appeals.deleteAllByEssayIn(mine);
            essays.deleteAll(mine);
        }

        // 4. Cuối cùng xóa user
        users.delete(users.getReferenceById(id));
    }
}
